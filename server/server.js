'use strict';
// Game Boy Printer relay.
// Guests' phones upload print-ready images here; the ESP32 on the LAN long-polls
// for the next job. Images are 2bpp Game Boy tile data: 160 px wide, 40 bytes per
// pixel row, height a multiple of 16 rows.

const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

// `npm start` reads the .env next to this file. Variables already set (by systemd, say) win.
// process.loadEnvFile arrived in Node 20.12; on anything older, export the variables yourself.
if (require.main === module && process.loadEnvFile) {
  try {
    process.loadEnvFile(path.join(__dirname, '.env'));
  } catch (e) {
    if (e.code !== 'ENOENT') console.error('could not read .env:', e.message);
  }
}

const PORT = Number(process.env.PORT) || 8790;
const HOST = process.env.HOST || '0.0.0.0'; // the ESP32 reaches this over the LAN
const GUEST_KEY = process.env.GUEST_KEY || '';
// The host's own code: everything a guest gets, plus the host panel. Leave unset for no host mode.
let HOST_KEY = (process.env.HOST_KEY || '').trim();
const DEVICE_KEY = process.env.DEVICE_KEY || '';
const MAX_ROWS = Number(process.env.MAX_ROWS) || 1152; // 8 Game Boy frames per job
const MAX_QUEUE = Number(process.env.MAX_QUEUE) || 50; // photos waiting; guests are told how many are ahead of them
// Minimum gap between jobs from one address. Off by default: at a party every phone on the house wifi
// arrives from the same address, so a per-address pause turns away guests who did nothing wrong.
const RATE_MS = Number(process.env.RATE_MS) || 0;

if (!GUEST_KEY || !DEVICE_KEY) {
  console.error('Set GUEST_KEY and DEVICE_KEY (see .env.example).');
  process.exit(1);
}

if (HOST_KEY && HOST_KEY.toUpperCase() === GUEST_KEY.toUpperCase()) {
  console.error('HOST_KEY is the same as GUEST_KEY, so every guest would be a host. Host mode is off until they differ.');
  HOST_KEY = '';
}

const WIDTH = 160;
const BYTES_PER_ROW = 40;
const BAND_BYTES = 640;
const LONG_POLL_MS = 25000;
const PRINT_TIMEOUT_MS = 5 * 60 * 1000;
const KEEP_FINISHED_MS = 10 * 60 * 1000;
const PAGE = path.join(__dirname, 'public', 'index.html');
// The party wall: a page the host leaves open on a big screen, showing recent prints and what the printer is doing.
const WALL_PAGE = path.join(__dirname, 'public', 'wall.html');
const TIDBITS_JS = path.join(__dirname, 'public', 'tidbits.js'); // facts and jokes, shared by both pages
const THEMES_JS = path.join(__dirname, 'public', 'themes.js'); // party themes, shared by both pages and this relay
const THEMES = require(THEMES_JS);
const WALL_PHOTOS = 120; // newest prints sent to the wall: it shows the newest and gives the older ones turns
const TONIGHT_MS = 18 * 60 * 60 * 1000; // "tonight" on the wall: long enough for one party, short enough to leave out the last one
// Demo printer: pretends to print whenever the real ESP32 is not connected.
// DEMO_PRINTER=1 only sets how it starts; the host can switch it while the relay runs.
let demo = process.env.DEMO_PRINTER === '1';
const GALLERY_DIR = process.env.GALLERY_DIR || path.join(__dirname, 'gallery');
const GALLERY_MAX = Number(process.env.GALLERY_MAX) || 200;
// Waiting and in-progress prints are kept on disk so a relay or printer restart loses nothing.
const QUEUE_DIR = process.env.QUEUE_DIR || path.join(__dirname, 'queue');
const MAX_TRIES = Number(process.env.MAX_TRIES) || 5; // attempts per print before giving up
const RETRY_WAIT_MS = process.env.RETRY_WAIT_MS === undefined ? 20000 : Number(process.env.RETRY_WAIT_MS);

// People who asked for the photo download: name and phone number, one line each. Never served over the web.
const GUESTS_FILE = process.env.GUESTS_FILE || path.join(__dirname, 'guests.csv');
const cleanZipName = (v) => String(v || '').replace(/[^\w.-]/g, '-').replace(/^[.-]+/, '').slice(0, THEMES.limits.zipName);
// The download is <name>.zip: the host's choice from the theme settings, else ZIP_NAME, else party-photos.
const ZIP_NAME_DEFAULT = cleanZipName(process.env.ZIP_NAME) || 'party-photos';

// The party theme the host picked: which preset, and their own headline, paper strip text, code hint and zip name.
// Blank means the preset's own (or for the zip name, the default above). Kept in a file so a restart keeps it.
const THEME_FILE = process.env.THEME_FILE || path.join(__dirname, 'theme.json');
const oneLine = (v, max) => String(v == null ? '' : v).replace(/[\x00-\x1f\x7f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, max);
function cleanTheme(b) {
  b = b || {};
  return {
    theme: THEMES.byId[b.theme] ? b.theme : 'christmas',
    headline: oneLine(b.headline, THEMES.limits.headline),
    strip: oneLine(b.strip, THEMES.limits.strip),
    hint: oneLine(b.hint, THEMES.limits.hint),
    zipName: cleanZipName(b.zipName),
  };
}
let theme = cleanTheme();
try {
  theme = cleanTheme(JSON.parse(fs.readFileSync(THEME_FILE, 'utf8')));
} catch (e) {
  if (e.code !== 'ENOENT') console.error(`could not read ${THEME_FILE}, using the Christmas theme:`, e.message);
}
const zipName = () => theme.zipName || ZIP_NAME_DEFAULT;
// What the pages need: never the zip name, which only the relay uses.
const publicTheme = () => ({ theme: theme.theme, headline: theme.headline, strip: theme.strip, hint: theme.hint });
// The two pages arrive with the theme already in them, so the right title shows before any code is entered.
// "<" is escaped so nothing in a headline can close the script tag.
function withTheme(file) {
  const json = JSON.stringify(publicTheme()).replace(/</g, '\\u003c');
  return fs.readFileSync(file, 'utf8').replace('<script>window.THEME=null</script>', `<script>window.THEME=${json}</script>`);
}
const zipTokens = new Map(); // token -> expiry time
const ZIP_TOKEN_MS = 60 * 60 * 1000;

const jobs = new Map(); // id -> job
const queue = []; // ids waiting for the printer
let waiter = null; // the ESP32's parked long-poll
let deviceLastSeen = Date.now(); // assume the ESP32 is about to reconnect, so the demo printer waits a minute after a restart
let deviceEverSeen = false; // the line above is a white lie; this one is for the host's diagnostics
const bridge = { rssi: null, up: null, st: null, ip: '', route: '' }; // what the printer bridge last said about itself
const gameboy = { seen: 0, rssi: null, up: null, ip: '', route: '', photos: 0, lastPhoto: 0, quietLogged: true }; // the second ESP32, the one a real Game Boy prints to
// It pings every 20 s while idle, so a minute without word means it is off or out of wifi range.
const gameboyOnline = () => Date.now() - gameboy.seen < 60000;
let paused = false; // the host can stop jobs going to the printer; photos keep queueing
const STARTED = Date.now();
const counts = { queued: 0, printed: 0, failed: 0 }; // since the relay started
const events = []; // the last few things that happened, for the host panel
const EVENTS_MAX = 30;
function logEvent(text) {
  events.push({ t: Date.now(), text });
  if (events.length > EVENTS_MAX) events.shift();
}
let printerAnswering = true; // what the ESP32 last said about the printer on its cable
let trouble = ''; // why the last print failed; cleared by the next good print
let holdUntil = 0; // after a failed print, pause before trying the printer again
const lastSubmit = new Map(); // ip -> time
const wrongCodes = new Map(); // ip -> { count, until }
const WRONG_CODE_LIMIT = 10;
const WRONG_CODE_WINDOW_MS = 10 * 60 * 1000;

// Too many wrong codes (guest, host or device key) from one address shuts that address out for a while.
function lockedOut(ip, now) {
  const w = wrongCodes.get(ip);
  return !!w && now <= w.until && w.count >= WRONG_CODE_LIMIT;
}
function countWrongCode(ip, now) {
  let w = wrongCodes.get(ip);
  if (w && now > w.until) w = undefined;
  wrongCodes.set(ip, { count: (w ? w.count : 0) + 1, until: w ? w.until : now + WRONG_CODE_WINDOW_MS });
}

// ---- board wifi ----
// The host can send a wifi network to both boards. Each board keeps up to five in its own flash and tries them,
// strongest first, the next time it boots or loses its network. Commands wait here, in memory only, until each
// board has confirmed it, or for a day. Passwords are never written to disk, logged, or sent back to a page.
const BOARDS = ['printer', 'gameboy'];
const WIFI_CMD_MS = 24 * 60 * 60 * 1000;
const wifiCmds = []; // { id, op: 'add'|'forget', ssid, password, created, waiting: Set of board names }
// What each board last said about its wifi: only boards with the new firmware report this.
const boardWifi = { printer: null, gameboy: null }; // { current, rssi, saved: [], builtin, t }

// A board with the new firmware sends wv=1 and its wifi state; an ack for the command it applied last time
// (wack=<id>, wres=<result>) comes along with it.
function noteBoardWifi(board, url) {
  if (url.searchParams.get('wv') !== '1') {
    boardWifi[board] = null;
    return false;
  }
  const ssid = (v) => String(v || '').slice(0, 64);
  boardWifi[board] = {
    current: ssid(url.searchParams.get('wnet')),
    rssi: numFrom(url, 'rssi', -200, 0),
    saved: url.searchParams.getAll('wsaved').slice(0, 8).map(ssid),
    builtin: ssid(url.searchParams.get('wbuiltin')),
    t: Date.now(),
  };
  const ack = url.searchParams.get('wack');
  const cmd = ack && wifiCmds.find((c) => c.id === ack);
  if (cmd && cmd.waiting.has(board)) {
    cmd.waiting.delete(board);
    const res = String(url.searchParams.get('wres') || 'ok').slice(0, 20);
    const name = board === 'printer' ? 'printer bridge' : 'Game Boy bridge';
    const what = cmd.op === 'add' ? 'saved' : 'forgot';
    const why = { full: 'it has five saved already', builtin: 'that one is built in', notfound: 'it did not have it', bad: 'name or password not accepted' };
    logEvent(res === 'ok' ? `${name} ${what} wifi network "${cmd.ssid}"` : `${name} did not ${cmd.op} wifi network "${cmd.ssid}": ${why[res] || res}`);
    if (!cmd.waiting.size) wifiCmds.splice(wifiCmds.indexOf(cmd), 1);
  }
  return true;
}

// The oldest command this board has not confirmed, as a response header. URL-encoded so any characters in a
// name or password survive; the board decodes it. Old firmware never asks (no wv=1) and never gets one.
function wifiHeaders(board) {
  if (!boardWifi[board]) return {};
  const cmd = wifiCmds.find((c) => c.waiting.has(board));
  if (!cmd) return {};
  const enc = encodeURIComponent;
  return { 'X-Wifi': `id=${cmd.id}&op=${cmd.op}&ssid=${enc(cmd.ssid)}` + (cmd.op === 'add' ? `&pass=${enc(cmd.password)}` : '') };
}

// For the host panel: names only.
function wifiStatus() {
  const now = Date.now();
  const board = (b) => (boardWifi[b] ? { current: boardWifi[b].current, saved: boardWifi[b].saved, builtin: boardWifi[b].builtin, age: Math.round((now - boardWifi[b].t) / 1000) } : null);
  return {
    printer: board('printer'),
    gameboy: board('gameboy'),
    pending: wifiCmds.map((c) => ({ id: c.id, op: c.op, ssid: c.ssid, waiting: [...c.waiting], age: Math.round((now - c.created) / 1000) })),
  };
}

const deviceOnline = () => Date.now() - deviceLastSeen < 60000;
const printerOnline = () => demo || deviceOnline();

// Always ticking, but only does anything while the demo printer is switched on.
let demoBusy = false;
setInterval(() => {
  if (!demo || demoBusy || deviceOnline() || !jobReady()) return;
  const job = takeNext();
  demoBusy = true;
  const rows = job.tiles.length / BYTES_PER_ROW;
  console.log(`job ${job.id} demo-printing ${rows} rows`);
  setTimeout(() => {
    demoBusy = false;
    if (job.state === 'printing') finishJob(job);
  }, 2000 + (rows / 144) * 2500); // roughly the pace of the real printer
}, 500).unref();

function sameKey(given, expected) {
  const a = Buffer.from(String(given || ''));
  const b = Buffer.from(expected);
  return a.length === b.length && crypto.timingSafeEqual(a, b);
}

// Guests may type the code by hand, so ignore case and stray spaces.
function guestKeyOk(given) {
  return sameKey(String(given || '').trim().toUpperCase(), GUEST_KEY.toUpperCase());
}
function hostKeyOk(given) {
  return !!HOST_KEY && sameKey(String(given || '').trim().toUpperCase(), HOST_KEY.toUpperCase());
}

// A whole number from the query string, or null when it is missing or silly.
function numFrom(url, name, lo, hi) {
  const raw = url.searchParams.get(name);
  const n = raw === null || raw === '' ? NaN : Number(raw);
  return Number.isFinite(n) && n >= lo && n <= hi ? Math.round(n) : null;
}
const lanIp = (req) => String(req.socket.remoteAddress || '').replace(/^::ffff:/, '');
// A board can reach the relay over the LAN or, from another house, through the Cloudflare tunnel. Through the
// tunnel the socket address is cloudflared's, so show the address Cloudflare saw instead.
const viaTunnel = (req) => !!(req.headers['cf-connecting-ip'] || req.headers['cf-ray']);
const deviceIp = (req) => String(req.headers['cf-connecting-ip'] || lanIp(req)).slice(0, 64);
const deviceRoute = (req) => (viaTunnel(req) ? 'internet' : 'lan');

function send(res, code, body, headers = {}) {
  const isBuf = Buffer.isBuffer(body);
  const data = isBuf ? body : Buffer.from(typeof body === 'string' ? body : JSON.stringify(body));
  res.writeHead(code, {
    'Content-Type': isBuf ? 'application/octet-stream' : typeof body === 'string' ? 'text/plain; charset=utf-8' : 'application/json',
    'Content-Length': data.length,
    'Cache-Control': 'no-store',
    ...headers,
  });
  res.end(data);
}

function readBody(req, limit) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    req.on('data', (c) => {
      size += c.length;
      if (size > limit) {
        // Keep draining (and discarding) so the 413 reply can still be delivered.
        chunks.length = 0;
        reject(Object.assign(new Error('too large'), { code: 413 }));
      } else chunks.push(c);
    });
    req.on('end', () => resolve(Buffer.concat(chunks)));
    req.on('error', reject);
  });
}

// Who to hold wrong codes against. CF-Connecting-IP is only believed from the tunnel (cloudflared on this
// machine, or an address listed in TRUSTED_PROXIES). Anyone else could send a new one with every guess.
const TRUSTED_PROXIES = new Set(['127.0.0.1', '::1', ...String(process.env.TRUSTED_PROXIES || '').split(',').map((a) => a.trim()).filter(Boolean)]);
function clientIp(req) {
  const from = lanIp(req);
  // Same address at both ends means this machine, reached by its LAN address rather than localhost.
  const tunnel = TRUSTED_PROXIES.has(from) || from === String(req.socket.localAddress || '').replace(/^::ffff:/, '');
  return (tunnel && req.headers['cf-connecting-ip']) || from || '?';
}

function exposureFrom(url) {
  const e = parseInt(url.searchParams.get('exposure'), 10);
  return e >= 1 && e <= 127 ? e : 64;
}

// ---- image helpers (used by the share-sheet endpoint) ----

// gray: Uint8 array of width*height, 255 = white. Returns Game Boy tile data.
function grayToTiles(gray, height) {
  const rows = Math.ceil(height / 16) * 16;
  const px = new Float32Array(WIDTH * rows).fill(255);
  for (let i = 0; i < WIDTH * height; i++) px[i] = gray[i];
  const tiles = Buffer.alloc(rows * BYTES_PER_ROW);
  for (let y = 0; y < rows; y++) {
    for (let x = 0; x < WIDTH; x++) {
      const i = y * WIDTH + x;
      const level = Math.max(0, Math.min(3, Math.round(px[i] / 85)));
      const err = px[i] - level * 85;
      // Floyd-Steinberg error diffusion
      if (x + 1 < WIDTH) px[i + 1] += (err * 7) / 16;
      if (y + 1 < rows) {
        if (x > 0) px[i + WIDTH - 1] += (err * 3) / 16;
        px[i + WIDTH] += (err * 5) / 16;
        if (x + 1 < WIDTH) px[i + WIDTH + 1] += err / 16;
      }
      const shade = 3 - level; // 0 = white, 3 = black
      const off = (Math.floor(y / 8) * 20 + Math.floor(x / 8)) * 16 + (y % 8) * 2;
      const mask = 0x80 >> (x % 8);
      if (shade & 1) tiles[off] |= mask;
      if (shade & 2) tiles[off + 1] |= mask;
    }
  }
  return tiles;
}

async function imageToTiles(buf) {
  let sharp;
  try {
    sharp = require('sharp');
  } catch {
    throw Object.assign(new Error('photo sharing is not installed on the relay (npm install)'), { code: 501 });
  }
  const { data, info } = await sharp(buf)
    .rotate() // honor the phone's orientation tag
    .resize({ width: WIDTH })
    .flatten({ background: '#ffffff' })
    .grayscale()
    .normalize()
    .raw()
    .toBuffer({ resolveWithObject: true });
  const height = Math.min(info.height, MAX_ROWS);
  const gray = new Uint8Array(WIDTH * height);
  for (let i = 0; i < gray.length; i++) gray[i] = data[i * info.channels];
  return grayToTiles(gray, height);
}

// ---- gallery: recent prints, kept on disk as raw tile data ----

const gallery = []; // { id, rows, t }, oldest first
fs.mkdirSync(GALLERY_DIR, { recursive: true });
for (const name of fs.readdirSync(GALLERY_DIR)) {
  const m = name.match(/^(\d+)-([0-9a-f]+)\.gbp$/);
  if (m) gallery.push({ id: m[2], t: Number(m[1]), rows: fs.statSync(path.join(GALLERY_DIR, name)).size / BYTES_PER_ROW });
}
gallery.sort((a, b) => a.t - b.t);

const galleryFile = (g) => path.join(GALLERY_DIR, `${g.t}-${g.id}.gbp`);

function addToGallery(id, tiles) {
  const entry = { id, rows: tiles.length / BYTES_PER_ROW, t: Date.now() };
  // Listed straight away so the sender sees it the moment they land back on the home screen.
  gallery.push(entry);
  while (gallery.length > GALLERY_MAX) fs.unlink(galleryFile(gallery.shift()), () => {});
  fs.writeFile(galleryFile(entry), tiles, (err) => {
    if (!err) return;
    console.error('gallery save failed:', err.message);
    const i = gallery.indexOf(entry);
    if (i >= 0) gallery.splice(i, 1);
  });
}

// ---- download of every photo as one zip ----

const CRC_TABLE = new Uint32Array(256).map((_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

const PNG_TONES = Buffer.from([0xf4, 0xf1, 0xe6, 0xa8, 0xa8, 0x98, 0x60, 0x62, 0x58, 0x1f, 0x2a, 0x1a]); // same four shades as the page
const PNG_SCALE = 4;

// Tile data -> a 4-color PNG, enlarged 4x so it is not postage-stamp sized on a phone.
function tilesToPng(tiles) {
  const rows = tiles.length / BYTES_PER_ROW;
  const line = WIDTH + 1; // filter byte + one byte per source pixel (four 2-bit copies of its shade)
  const raw = Buffer.alloc(line * rows * PNG_SCALE);
  for (let y = 0; y < rows; y++) {
    const first = y * PNG_SCALE * line;
    for (let x = 0; x < WIDTH; x++) {
      const off = ((y >> 3) * 20 + (x >> 3)) * 16 + (y & 7) * 2;
      const mask = 0x80 >> (x & 7);
      raw[first + 1 + x] = ((tiles[off] & mask ? 1 : 0) | (tiles[off + 1] & mask ? 2 : 0)) * 0x55;
    }
    for (let k = 1; k < PNG_SCALE; k++) raw.copy(raw, first + k * line, first, first + line);
  }
  const chunk = (type, data) => {
    const body = Buffer.concat([Buffer.from(type), data]);
    const out = Buffer.alloc(body.length + 8);
    out.writeUInt32BE(data.length, 0);
    body.copy(out, 4);
    out.writeUInt32BE(crc32(body), body.length + 4);
    return out;
  };
  const head = Buffer.alloc(13);
  head.writeUInt32BE(WIDTH * PNG_SCALE, 0);
  head.writeUInt32BE(rows * PNG_SCALE, 4);
  head[8] = 2; // bits per pixel
  head[9] = 3; // palette
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', head),
    chunk('PLTE', PNG_TONES),
    chunk('IDAT', require('zlib').deflateSync(raw)),
    chunk('IEND', Buffer.alloc(0)),
  ]);
}

// files: [{ name, data, t }]. Stored without compression (PNGs are already compressed).
function makeZip(files) {
  const parts = [];
  const central = [];
  let offset = 0;
  for (const f of files) {
    const name = Buffer.from(f.name);
    const d = new Date(f.t);
    const time = (d.getHours() << 11) | (d.getMinutes() << 5) | (d.getSeconds() >> 1);
    const date = ((d.getFullYear() - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate();
    const crc = crc32(f.data);
    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0);
    local.writeUInt16LE(20, 4);
    local.writeUInt16LE(time, 10);
    local.writeUInt16LE(date, 12);
    local.writeUInt32LE(crc, 14);
    local.writeUInt32LE(f.data.length, 18);
    local.writeUInt32LE(f.data.length, 22);
    local.writeUInt16LE(name.length, 26);
    const entry = Buffer.alloc(46);
    entry.writeUInt32LE(0x02014b50, 0);
    entry.writeUInt16LE(20, 4);
    entry.writeUInt16LE(20, 6);
    entry.writeUInt16LE(time, 12);
    entry.writeUInt16LE(date, 14);
    entry.writeUInt32LE(crc, 16);
    entry.writeUInt32LE(f.data.length, 20);
    entry.writeUInt32LE(f.data.length, 24);
    entry.writeUInt16LE(name.length, 28);
    entry.writeUInt32LE(offset, 42);
    parts.push(local, name, f.data);
    central.push(entry, name);
    offset += 30 + name.length + f.data.length;
  }
  const dir = Buffer.concat(central);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0);
  end.writeUInt16LE(files.length, 8);
  end.writeUInt16LE(files.length, 10);
  end.writeUInt32LE(dir.length, 12);
  end.writeUInt32LE(offset, 16);
  return Buffer.concat([...parts, dir, end]);
}

async function galleryZip() {
  const files = [];
  const folder = zipName();
  const pad = (n) => String(n).padStart(2, '0');
  for (const g of gallery.slice()) {
    let tiles;
    try {
      tiles = await fs.promises.readFile(galleryFile(g));
    } catch {
      continue;
    }
    if (!tiles.length || tiles.length % BYTES_PER_ROW !== 0) continue;
    const d = new Date(g.t);
    const stamp = `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`;
    files.push({ name: `${folder}/${stamp}-${g.id.slice(0, 4)}.png`, data: tilesToPng(tiles), t: g.t });
  }
  return makeZip(files);
}

const csvCell = (v) => `"${String(v).replace(/"/g, '""')}"`;
// A name is typed by a guest and opened by the host, often in a spreadsheet, where a leading = + - or @ makes
// it a formula. An apostrophe keeps it text; it comes off again for the host panel.
const asText = (v) => (/^[=+\-@]/.test(v) ? `'${v}` : v);
const fromText = (v) => v.replace(/^'(?=[=+\-@])/, '');

// One line of the guests file back into its cells (the reverse of csvCell).
function csvLine(line) {
  const cells = [];
  const re = /"((?:[^"]|"")*)"|([^,]*)/y;
  let i = 0;
  while (i <= line.length) {
    re.lastIndex = i;
    const m = re.exec(line);
    cells.push(m[1] !== undefined ? m[1].replace(/""/g, '"') : m[2]);
    i = re.lastIndex + 1; // skip the comma
  }
  return cells;
}

async function readGuests() {
  let text;
  try {
    text = await fs.promises.readFile(GUESTS_FILE, 'utf8');
  } catch {
    return [];
  }
  return text.split('\n').slice(1).filter((l) => l.trim()).map((l) => {
    const c = csvLine(l.replace(/\r$/, ''));
    return { when: c[0] || '', name: fromText(c[1] || ''), phone: c[2] || '' };
  });
}

// The host's test page: four gray bars, a checkerboard and a fine dither, one Game Boy screen tall.
function testPage() {
  const rows = 144;
  const tiles = Buffer.alloc(rows * BYTES_PER_ROW);
  for (let y = 0; y < rows; y++) {
    for (let x = 0; x < WIDTH; x++) {
      let shade;
      if (y < 96) shade = Math.floor(x / 40);
      else if (y < 120) shade = (((x >> 3) + (y >> 3)) & 1) * 3;
      else shade = ((x + y) & 1) * 3;
      if (x === 0 || x === WIDTH - 1 || y === 0 || y === rows - 1) shade = 3;
      const off = ((y >> 3) * 20 + (x >> 3)) * 16 + (y & 7) * 2;
      const mask = 0x80 >> (x & 7);
      if (shade & 1) tiles[off] |= mask;
      if (shade & 2) tiles[off + 1] |= mask;
    }
  }
  return tiles;
}

// ---- queue ----

// source says where the picture came from (web, share, reprint, gameboy, host), for the host's queue view.
// The Game Boy and the host skip the queue limit and the per-phone pause: they are not guests' phones.
function enqueue(req, tiles, exposure, source, showInGallery = true) {
  const ip = clientIp(req);
  const now = Date.now();
  if (source !== 'gameboy' && source !== 'host') {
    if (queue.length >= MAX_QUEUE) return { code: 429, error: 'The line for the printer is full. Try again in a few minutes.' };
    if (RATE_MS > 0 && now - (lastSubmit.get(ip) || 0) < RATE_MS) return { code: 429, error: 'Slow down a little, then try again.' };
    lastSubmit.set(ip, now);
  }
  const job = { id: crypto.randomBytes(6).toString('hex'), tiles, exposure, source, tries: 0, state: 'queued', msg: '', created: now, updated: now };
  try {
    fs.writeFileSync(queueFile(job.id), tiles);
  } catch (e) {
    console.error('queue save failed:', e.message);
  }
  jobs.set(job.id, job);
  queue.push(job.id);
  saveQueue();
  if (showInGallery) addToGallery(job.id, tiles);
  counts.queued += 1;
  logEvent(`queued ${job.id.slice(0, 4)} (${source}, ${tiles.length / BYTES_PER_ROW} rows)`);
  console.log(`job ${job.id} queued: ${tiles.length / BYTES_PER_ROW} rows from ${ip} (${source})`);
  wakeWaiter();
  return { code: 200, id: job.id, position: queue.length };
}

// Nudge the ESP32's parked poll when there is something it may have.
function wakeWaiter() {
  if (waiter && jobReady()) {
    const w = waiter;
    waiter = null;
    w();
  }
}

const queueFile = (id) => path.join(QUEUE_DIR, `${id}.gbp`);

function saveQueue() {
  const printing = [...jobs.values()].filter((j) => j.state === 'printing').map((j) => j.id);
  const list = printing.concat(queue).map((id) => ({ id, exposure: jobs.get(id).exposure, tries: jobs.get(id).tries, source: jobs.get(id).source, created: jobs.get(id).created }));
  try {
    fs.writeFileSync(path.join(QUEUE_DIR, 'queue.json.tmp'), JSON.stringify(list));
    fs.renameSync(path.join(QUEUE_DIR, 'queue.json.tmp'), path.join(QUEUE_DIR, 'queue.json'));
  } catch (e) {
    console.error('queue save failed:', e.message);
  }
}

// Bring back whatever was waiting (or mid-print) when the relay last stopped.
fs.mkdirSync(QUEUE_DIR, { recursive: true });
try {
  for (const e of JSON.parse(fs.readFileSync(path.join(QUEUE_DIR, 'queue.json'), 'utf8'))) {
    if (!/^[0-9a-f]+$/.test(String(e.id))) continue;
    let tiles;
    try {
      tiles = fs.readFileSync(queueFile(e.id));
    } catch {
      continue;
    }
    if (!tiles.length || tiles.length % BAND_BYTES !== 0) continue;
    const source = /^[a-z]{1,12}$/.test(String(e.source)) ? e.source : 'web';
    jobs.set(e.id, { id: e.id, tiles, exposure: Number(e.exposure) || 64, source, tries: Number(e.tries) || 0, state: 'queued', msg: '', created: Number(e.created) || Date.now(), updated: Date.now() });
    queue.push(e.id);
  }
  if (queue.length) console.log(`restored ${queue.length} waiting print(s) from disk`);
} catch (e) {
  if (e.code !== 'ENOENT') console.error('queue restore failed:', e.message);
}
for (const name of fs.readdirSync(QUEUE_DIR)) {
  const m = name.match(/^([0-9a-f]+)\.gbp$/);
  if (m && !jobs.has(m[1])) fs.unlink(path.join(QUEUE_DIR, name), () => {}); // leftovers
}

const jobReady = () => queue.length > 0 && !paused && Date.now() >= holdUntil;

function takeNext() {
  const job = jobs.get(queue.shift());
  job.state = 'printing';
  job.msg = '';
  job.updated = Date.now();
  saveQueue();
  return job;
}

function finishJob(job) {
  job.state = 'done';
  job.msg = '';
  trouble = '';
  job.updated = Date.now();
  job.tiles = null;
  fs.unlink(queueFile(job.id), () => {});
  saveQueue();
  counts.printed += 1;
  logEvent(`printed ${job.id.slice(0, 4)}`);
  console.log(`job ${job.id} done`);
}

// The host took a waiting print out of line. It stays tracked for a while so its sender's page can say so.
function cancelJob(job) {
  const i = queue.indexOf(job.id);
  if (i >= 0) queue.splice(i, 1);
  job.state = 'error';
  job.msg = 'The host took this print out of the line.';
  job.updated = Date.now();
  job.tiles = null;
  fs.unlink(queueFile(job.id), () => {});
}

// A failed print goes back to the front of the line, up to MAX_TRIES attempts.
function failJob(job, msg) {
  // A printer that is switched off or unplugged printed nothing, so that does not use up a try.
  const missing = /^no answer from printer/i.test(msg);
  if (!missing) job.tries += 1;
  trouble = missing ? 'missing' : 'error';
  job.updated = Date.now();
  counts.failed += 1;
  logEvent(`failed ${job.id.slice(0, 4)}${job.tries >= MAX_TRIES ? ' for good' : ', back in line'}: ${String(msg).slice(0, 80)}`);
  if (job.tries >= MAX_TRIES) {
    job.state = 'error';
    job.msg = msg;
    job.tiles = null;
    fs.unlink(queueFile(job.id), () => {});
    console.log(`job ${job.id} gave up after ${job.tries} tries: ${msg}`);
  } else {
    job.state = 'queued';
    job.msg = msg;
    queue.unshift(job.id);
    holdUntil = Date.now() + RETRY_WAIT_MS;
    console.log(`job ${job.id} failed (try ${job.tries}/${MAX_TRIES}), back in line: ${msg}`);
  }
  saveQueue();
}

// Wake the ESP32's parked poll once the pause after a failure is over.
setInterval(wakeWaiter, 1000).unref();

function handOut(res) {
  const job = takeNext();
  send(res, 200, job.tiles, { 'X-Job-Id': job.id, 'X-Exposure': String(job.exposure), 'X-Demo': demo && !printerAnswering ? '1' : '0', ...wifiHeaders('printer') });
}

setInterval(() => {
  const now = Date.now();
  for (const [id, job] of jobs) {
    if (job.state === 'printing' && now - job.updated > PRINT_TIMEOUT_MS) {
      failJob(job, 'The printer never confirmed this print.');
    } else if ((job.state === 'done' || job.state === 'error') && now - job.updated > KEEP_FINISHED_MS) {
      jobs.delete(id);
    }
  }
  for (const [ip, t] of lastSubmit) if (now - t > 60000) lastSubmit.delete(ip);
  for (const [token, until] of zipTokens) if (now > until) zipTokens.delete(token);
  for (const [ip, w] of wrongCodes) if (now > w.until) wrongCodes.delete(ip);
  for (let i = wifiCmds.length - 1; i >= 0; i--) {
    if (now - wifiCmds[i].created > WIFI_CMD_MS) {
      logEvent(`gave up sending wifi network "${wifiCmds[i].ssid}" to the ${[...wifiCmds[i].waiting].join(' and ')} bridge`);
      wifiCmds.splice(i, 1);
    }
  }
  if (gameboy.seen && !gameboy.quietLogged && !gameboyOnline()) {
    gameboy.quietLogged = true;
    logEvent('Game Boy bridge went quiet (switched off or out of wifi range?)');
  }
}, 30000).unref();

// ---- routes ----

async function handle(req, res) {
  const url = new URL(req.url, 'http://x');
  const p = url.pathname;

  if (req.method === 'GET' && (p === '/' || p === '/index.html')) {
    return send(res, 200, withTheme(PAGE), { 'Content-Type': 'text/html; charset=utf-8' });
  }
  // The wall page itself is open to anyone, like the guest page: it shows nothing until it has the code.
  if (req.method === 'GET' && (p === '/wall' || p === '/wall/' || p === '/wall.html')) {
    return send(res, 200, withTheme(WALL_PAGE), { 'Content-Type': 'text/html; charset=utf-8' });
  }
  if (req.method === 'GET' && p === '/themes.js') {
    return send(res, 200, fs.readFileSync(THEMES_JS, 'utf8'), { 'Content-Type': 'text/javascript; charset=utf-8' });
  }
  if (req.method === 'GET' && p === '/tidbits.js') {
    return send(res, 200, fs.readFileSync(TIDBITS_JS, 'utf8'), { 'Content-Type': 'text/javascript; charset=utf-8' });
  }

  // Device endpoints: the boards, over the LAN or through the Cloudflare tunnel from another house. The key
  // comes in the X-Device-Key header (or ?key= from boards with older firmware). A wrong key counts toward the
  // same per-address lockout as wrong guest codes, and the answer is the same 404 as for a page that does not
  // exist. A right key is let through even from a locked-out address: at a party the boards share one public
  // address with every guest's phone, and a long random key cannot be guessed ten tries at a time anyway.
  if (p.startsWith('/device/')) {
    if (!sameKey(req.headers['x-device-key'] || url.searchParams.get('key'), DEVICE_KEY)) {
      const ip = clientIp(req);
      const now = Date.now();
      if (!lockedOut(ip, now)) {
        countWrongCode(ip, now);
        if (lockedOut(ip, now)) logEvent(`too many wrong keys from ${ip}: locked out for a while`);
      }
      return send(res, 404, 'not found');
    }
    // Only the printer bridge's own two calls count as "the printer bridge is online".
    // The Game Boy bridge uses this same door and must not make the printer look alive.
    if (p === '/device/next' || p === '/device/done') {
      if (!deviceEverSeen || !deviceOnline()) logEvent(`printer bridge connected (${deviceRoute(req) === 'lan' ? 'LAN' : 'over the internet'})`);
      deviceLastSeen = Date.now();
      deviceEverSeen = true;
      bridge.ip = deviceIp(req);
      bridge.route = deviceRoute(req);
    }

    if (req.method === 'GET' && p === '/device/next') {
      // Optional extras from the bridge, kept for the host's diagnostics.
      bridge.rssi = numFrom(url, 'rssi', -200, 0);
      bridge.up = numFrom(url, 'up', 0, 1e9);
      bridge.st = numFrom(url, 'st', 0, 255);
      noteBoardWifi('printer', url);
      // A job still marked printing means the ESP32 restarted mid-print.
      for (const job of [...jobs.values()]) {
        if (job.state === 'printing') failJob(job, 'The printer bridge restarted during this print.');
      }
      // The ESP32 says whether a printer answered it. With none attached, keep the photos here.
      const answering = url.searchParams.get('ready') !== '0';
      if (answering !== printerAnswering) logEvent(answering ? 'printer is answering' : 'printer stopped answering');
      printerAnswering = answering;
      // With the demo printer on, the job still goes to the ESP32, which pretends to print it.
      if (!printerAnswering && !demo) {
        trouble = 'missing';
        const t = setTimeout(() => send(res, 204, '', wifiHeaders('printer')), 5000);
        req.on('close', () => clearTimeout(t));
        return;
      }
      if (trouble === 'missing') trouble = '';
      if (jobReady()) return handOut(res);
      if (waiter) waiter(); // release an older parked poll
      if (wifiHeaders('printer')['X-Wifi']) return send(res, 204, '', wifiHeaders('printer')); // a wifi command first
      const timer = setTimeout(() => {
        waiter = null;
        send(res, 204, '', wifiHeaders('printer'));
      }, LONG_POLL_MS);
      waiter = () => {
        clearTimeout(timer);
        if (res.writableEnded || res.destroyed) return;
        // The demo printer may have been switched off while this poll was parked with no printer attached.
        if (jobReady() && (printerAnswering || demo)) handOut(res);
        else send(res, 204, '', wifiHeaders('printer'));
      };
      const mine = waiter;
      req.on('close', () => {
        clearTimeout(timer);
        if (waiter === mine) waiter = null;
      });
      return;
    }

    if (req.method === 'POST' && p === '/device/done') {
      const job = jobs.get(url.searchParams.get('id'));
      if (job && job.state === 'printing') {
        if (url.searchParams.get('ok') === '1') finishJob(job);
        else failJob(job, url.searchParams.get('msg') || 'The printer reported a problem.');
      }
      return send(res, 200, { ok: true });
    }

    // A photo straight from a real Game Boy Camera, already in the printer's own format.
    if (req.method === 'POST' && p === '/device/photo') {
      let tiles;
      try {
        tiles = await readBody(req, MAX_ROWS * BYTES_PER_ROW);
      } catch (e) {
        if (e.code !== 413) throw e;
        tiles = null;
      }
      if (!tiles || !tiles.length || tiles.length % BAND_BYTES !== 0) {
        return send(res, 400, { error: 'That is not a size the printer accepts.' });
      }
      gameboy.seen = Date.now();
      gameboy.quietLogged = false;
      gameboy.ip = deviceIp(req);
      gameboy.route = deviceRoute(req);
      const r = enqueue(req, tiles, exposureFrom(url), 'gameboy');
      if (r.code === 200) {
        gameboy.photos++;
        gameboy.lastPhoto = Date.now();
      }
      return send(res, r.code, r.code === 200 ? { ok: true, id: r.id } : r);
    }

    // "Still here" from the Game Boy bridge. The answer carries a wifi command for it, if one is waiting.
    if (req.method === 'GET' && p === '/device/ping') {
      if (url.searchParams.get('who') === 'gameboy') {
        if (Date.now() - gameboy.seen > 60000) logEvent(`Game Boy bridge checked in (${deviceRoute(req) === 'lan' ? 'LAN' : 'over the internet'})`);
        gameboy.seen = Date.now();
        gameboy.quietLogged = false;
        gameboy.ip = deviceIp(req);
        gameboy.route = deviceRoute(req);
        gameboy.rssi = numFrom(url, 'rssi', -200, 0);
        gameboy.up = numFrom(url, 'up', 0, 1e9);
        noteBoardWifi('gameboy', url);
        return send(res, 200, { ok: true }, wifiHeaders('gameboy'));
      }
      return send(res, 200, { ok: true });
    }
    return send(res, 404, 'not found');
  }

  if (p.startsWith('/api/')) {
    const ip = clientIp(req);
    const now = Date.now();
    if (lockedOut(ip, now)) {
      return send(res, 429, { error: 'Too many wrong codes. Try again in a few minutes.' });
    }
    if (!url.searchParams.get('k')) return send(res, 403, { error: 'Enter the code on the printer.' }); // no guess made
    const isHost = hostKeyOk(url.searchParams.get('k'));
    if (!isHost && !guestKeyOk(url.searchParams.get('k'))) {
      countWrongCode(ip, now);
      return send(res, 403, { error: 'That code is not right. Check the code on the printer.' });
    }

    if (req.method === 'GET' && p === '/api/info') {
      return send(res, 200, { online: printerOnline(), demo: demo && (!deviceOnline() || !printerAnswering), trouble: deviceOnline() ? trouble : '', queued: queue.length, maxRows: MAX_ROWS, paused, host: isHost, theme: publicTheme() });
    }

    // ---- host only: controls and diagnostics ----
    if (p.startsWith('/api/host/')) {
      if (!isHost) return send(res, 403, { error: 'That part is for the host.' });
      const on = url.searchParams.get('on') === '1';
      const secs = (t) => Math.round((now - t) / 1000);

      if (req.method === 'GET' && p === '/api/host/status') {
        const printing = [...jobs.values()].filter((j) => j.state === 'printing').map((j) => j.id);
        return send(res, 200, {
          uptime: secs(STARTED),
          demo,
          paused,
          trouble,
          printer: { online: deviceOnline() && deviceEverSeen, lastSeen: deviceEverSeen ? secs(deviceLastSeen) : null, answering: printerAnswering, rssi: bridge.rssi, up: bridge.up, st: bridge.st, ip: bridge.ip, route: bridge.route },
          gameboy: { online: gameboyOnline(), lastSeen: gameboy.seen ? secs(gameboy.seen) : null, rssi: gameboy.rssi, up: gameboy.up, ip: gameboy.ip, route: gameboy.route, photos: gameboy.photos, lastPhoto: gameboy.lastPhoto ? secs(gameboy.lastPhoto) : null },
          wifi: wifiStatus(),
          queue: printing.concat(queue).map((id) => {
            const j = jobs.get(id);
            return { id, state: j.state, rows: j.tiles ? j.tiles.length / BYTES_PER_ROW : 0, tries: j.tries, msg: j.msg, source: j.source, age: secs(j.created) };
          }),
          counts,
          photos: gallery.length,
          signups: (await readGuests()).length,
          events: events.slice().reverse(),
          theme: { ...theme, zipDefault: ZIP_NAME_DEFAULT },
        });
      }

      if (req.method === 'POST' && p === '/api/host/pause') {
        if (paused !== on) logEvent(on ? 'paused by the host' : 'resumed by the host');
        paused = on;
        wakeWaiter();
        return send(res, 200, { ok: true, paused });
      }

      if (req.method === 'POST' && p === '/api/host/demo') {
        if (demo !== on) logEvent(on ? 'demo printer switched on' : 'demo printer switched off');
        demo = on;
        return send(res, 200, { ok: true, demo });
      }

      if (req.method === 'POST' && p === '/api/host/theme') {
        let body;
        try {
          body = JSON.parse((await readBody(req, 4000)).toString('utf8'));
        } catch {
          return send(res, 400, { error: 'That did not come through. Try again.' });
        }
        if (!body || !THEMES.byId[body.theme]) return send(res, 400, { error: 'There is no theme by that name.' });
        const next = cleanTheme(body);
        try {
          await fs.promises.writeFile(THEME_FILE + '.tmp', JSON.stringify(next, null, 2) + '\n');
          await fs.promises.rename(THEME_FILE + '.tmp', THEME_FILE);
        } catch (e) {
          console.error('could not save the theme:', e.message);
          return send(res, 500, { error: 'Could not save the theme on the relay.' });
        }
        theme = next;
        logEvent(`theme set to ${THEMES.byId[theme.theme].name}: ${THEMES.resolve(theme).headline}`);
        return send(res, 200, { ok: true, theme: { ...theme, zipDefault: ZIP_NAME_DEFAULT } });
      }

      // A wifi network for both boards to save, or one for them to forget. Body: { op, ssid, password }.
      if (req.method === 'POST' && p === '/api/host/wifi') {
        let body;
        try {
          body = JSON.parse((await readBody(req, 2000)).toString('utf8'));
        } catch {
          return send(res, 400, { error: 'That did not come through. Try again.' });
        }
        const op = body && body.op === 'forget' ? 'forget' : 'add';
        const ssid = String((body && body.ssid) || '');
        const password = op === 'add' ? String((body && body.password) || '') : '';
        if (!ssid.trim() || Buffer.byteLength(ssid) > 32 || /[\x00-\x1f]/.test(ssid)) return send(res, 400, { error: 'A network name is 1 to 32 characters.' });
        if (password && (password.length < 8 || password.length > 63 || /[^\x20-\x7e]/.test(password))) {
          return send(res, 400, { error: 'A wifi password is 8 to 63 characters (leave it empty for an open network).' });
        }
        // A newer command for the same network replaces any older one still waiting.
        for (let i = wifiCmds.length - 1; i >= 0; i--) if (wifiCmds[i].ssid === ssid) wifiCmds.splice(i, 1);
        wifiCmds.push({ id: crypto.randomBytes(4).toString('hex'), op, ssid, password, created: now, waiting: new Set(BOARDS) });
        logEvent(op === 'add' ? `wifi network "${ssid}" queued for both bridges` : `both bridges asked to forget wifi network "${ssid}"`);
        // The printer bridge's poll may be parked for up to 25 s: answer it now so the command goes straight out.
        if (waiter) {
          const w = waiter;
          waiter = null;
          w();
        }
        return send(res, 200, { ok: true, wifi: wifiStatus() });
      }

      if (req.method === 'POST' && p === '/api/host/test') {
        const r = enqueue(req, testPage(), exposureFrom(url), 'host', false);
        return send(res, r.code, r);
      }

      const cm = p.match(/^\/api\/host\/cancel\/([0-9a-f]+)$/);
      if (req.method === 'POST' && cm) {
        const job = jobs.get(cm[1]);
        if (job && job.state === 'printing') return send(res, 409, { error: 'That one is already printing. Too late.' });
        if (!job || !queue.includes(job.id)) return send(res, 404, { error: 'That print is not in line any more.' });
        cancelJob(job);
        saveQueue();
        logEvent(`canceled ${job.id.slice(0, 4)}`);
        return send(res, 200, { ok: true });
      }

      if (req.method === 'POST' && p === '/api/host/clear') {
        const waiting = queue.map((id) => jobs.get(id));
        waiting.forEach(cancelJob);
        saveQueue();
        if (waiting.length) logEvent(`queue cleared (${waiting.length} removed)`);
        return send(res, 200, { ok: true, removed: waiting.length });
      }

      const xm = p.match(/^\/api\/host\/remove\/([0-9a-f]+)$/);
      if (req.method === 'POST' && xm) {
        const i = gallery.findIndex((x) => x.id === xm[1]);
        if (i < 0) return send(res, 404, { error: 'That photo is gone.' });
        const [g] = gallery.splice(i, 1);
        fs.unlink(galleryFile(g), () => {});
        logEvent(`photo ${g.id.slice(0, 4)} removed from the gallery`);
        return send(res, 200, { ok: true });
      }

      if (req.method === 'GET' && p === '/api/host/guests') {
        return send(res, 200, { guests: await readGuests() });
      }
      return send(res, 404, 'not found');
    }

    if (req.method === 'POST' && p === '/api/print') {
      const tiles = await readBody(req, MAX_ROWS * BYTES_PER_ROW);
      if (!tiles.length || tiles.length % BAND_BYTES !== 0) return send(res, 400, { error: 'That image is not a size the printer accepts.' });
      const r = enqueue(req, tiles, exposureFrom(url), 'web', url.searchParams.get('gallery') !== '0');
      return send(res, r.code, r);
    }

    if (req.method === 'POST' && p === '/api/share') {
      const img = await readBody(req, 25 * 1024 * 1024);
      let tiles;
      try {
        tiles = await imageToTiles(img);
      } catch (e) {
        return send(res, e.code || 400, { error: e.code ? e.message : 'Could not read that image. Send a JPEG or PNG.' });
      }
      const r = enqueue(req, tiles, exposureFrom(url), 'share');
      return send(res, r.code, r);
    }

    if (req.method === 'GET' && p === '/api/gallery') {
      return send(res, 200, { photos: gallery.slice().reverse().map((g) => ({ id: g.id, rows: g.rows, t: g.t })) });
    }

    // Everything the party wall shows, in one call it can repeat every few seconds. Read-only.
    // A photo's state is only sent while it is still waiting or printing, so the wall can say so.
    if (req.method === 'GET' && p === '/api/wall') {
      return send(res, 200, {
        online: printerOnline(),
        trouble: deviceOnline() ? trouble : '',
        paused,
        printing: [...jobs.values()].some((j) => j.state === 'printing'),
        queued: queue.length,
        tonight: gallery.filter((g) => now - g.t < TONIGHT_MS).length,
        // Running totals since the relay started: the wall plays a sound when either goes up.
        sent: counts.queued,
        printed: counts.printed,
        // For the wall's scan-to-join QR code. Always the guest code, even when the host's code opened the wall;
        // anyone who got this far already holds one or the other.
        join: GUEST_KEY,
        theme: publicTheme(),
        photos: gallery.slice(-WALL_PHOTOS).reverse().map((g) => {
          const j = jobs.get(g.id);
          return { id: g.id, rows: g.rows, t: g.t, state: j && (j.state === 'queued' || j.state === 'printing') ? j.state : undefined };
        }),
      });
    }

    const gm = p.match(/^\/api\/gallery\/([0-9a-f]+)$/);
    if (req.method === 'GET' && gm) {
      const g = gallery.find((x) => x.id === gm[1]);
      if (!g) return send(res, 404, { error: 'That photo is gone.' });
      return send(res, 200, await fs.promises.readFile(galleryFile(g)), { 'Cache-Control': 'private, max-age=604800' });
    }

    // Name and phone number first; then they get a link to the zip of every photo.
    if (req.method === 'POST' && p === '/api/signup') {
      let body;
      try {
        body = JSON.parse((await readBody(req, 2000)).toString('utf8'));
      } catch {
        return send(res, 400, { error: 'That did not come through. Try again.' });
      }
      const name = String((body && body.name) || '').replace(/[\x00-\x1f]/g, ' ').trim().slice(0, 60);
      const phone = String((body && body.phone) || '').replace(/[^0-9+]/g, '');
      if (!name) return send(res, 400, { error: 'Add your name.' });
      if (phone.replace(/\D/g, '').length < 7 || phone.length > 16) return send(res, 400, { error: 'That phone number does not look right.' });
      const fresh = !fs.existsSync(GUESTS_FILE);
      await fs.promises.appendFile(GUESTS_FILE, (fresh ? 'when,name,phone\n' : '') + [new Date().toISOString(), asText(name), phone].map(csvCell).join(',') + '\n', { mode: 0o600 });
      const token = crypto.randomBytes(12).toString('hex');
      zipTokens.set(token, now + ZIP_TOKEN_MS);
      console.log('photo download signup recorded');
      return send(res, 200, { token, photos: gallery.length, file: `${zipName()}.zip` });
    }

    if (req.method === 'GET' && p === '/api/zip') {
      if (!((zipTokens.get(url.searchParams.get('t')) || 0) > now)) return send(res, 403, { error: 'Add your name and number first.' });
      if (!gallery.length) return send(res, 404, { error: 'No photos yet.' });
      return send(res, 200, await galleryZip(), { 'Content-Type': 'application/zip', 'Content-Disposition': `attachment; filename="${zipName()}.zip"` });
    }

    const rm = p.match(/^\/api\/reprint\/([0-9a-f]+)$/);
    if (req.method === 'POST' && rm) {
      const g = gallery.find((x) => x.id === rm[1]);
      if (!g) return send(res, 404, { error: 'That photo is gone.' });
      const r = enqueue(req, await fs.promises.readFile(galleryFile(g)), exposureFrom(url), 'reprint', false);
      return send(res, r.code, r);
    }

    const m = p.match(/^\/api\/job\/([0-9a-f]+)$/);
    if (req.method === 'GET' && m) {
      const job = jobs.get(m[1]);
      if (!job) return send(res, 404, { error: 'That print is no longer tracked.' });
      const ahead = queue.indexOf(job.id);
      return send(res, 200, { state: job.state, msg: job.msg, tries: job.tries, trouble: deviceOnline() ? trouble : '', position: ahead + 1, online: printerOnline(), paused });
    }
  }

  send(res, 404, 'not found');
}

const server = http.createServer((req, res) => {
  handle(req, res).catch((e) => {
    if (res.headersSent) return res.destroy();
    if (e.code === 413) send(res, 413, { error: 'That image is too large.' });
    else {
      console.error(e);
      send(res, 500, { error: 'Something went wrong on the relay.' });
    }
  });
});

if (require.main === module) {
  server.listen(PORT, HOST, () => console.log(`Game Boy Printer relay listening on ${HOST}:${PORT}`));
}

module.exports = { server, grayToTiles, clientIp };
