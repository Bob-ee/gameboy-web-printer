'use strict';
// Relay tests: node's own runner, no dependencies. Run with `npm test`.
// Everything the relay writes goes to a temporary folder, so a real gallery and queue are never touched.

const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'gbprint-test-'));
Object.assign(process.env, {
  GUEST_KEY: 'guest1',
  HOST_KEY: 'host1',
  DEVICE_KEY: 'device1',
  GALLERY_DIR: path.join(dir, 'gallery'),
  QUEUE_DIR: path.join(dir, 'queue'),
  GUESTS_FILE: path.join(dir, 'guests.csv'),
  THEME_FILE: path.join(dir, 'theme.json'),
  TRUSTED_PROXIES: '192.168.1.9',
});
const { server, clientIp } = require('../server.js');

let base;
before(async () => {
  await new Promise((done) => server.listen(0, '127.0.0.1', done));
  base = `http://127.0.0.1:${server.address().port}`;
});
after(() => {
  server.closeAllConnections();
  server.close();
  fs.rmSync(dir, { recursive: true, force: true, maxRetries: 5 });
});

const fake = (remoteAddress, header, localAddress = '192.168.1.2') => ({
  headers: header ? { 'cf-connecting-ip': header } : {},
  socket: { remoteAddress, localAddress },
});

test('CF-Connecting-IP is believed from the tunnel only', () => {
  assert.equal(clientIp(fake('127.0.0.1', '203.0.113.5')), '203.0.113.5');
  assert.equal(clientIp(fake('::1', '203.0.113.5')), '203.0.113.5');
  assert.equal(clientIp(fake('::ffff:192.168.1.2', '203.0.113.5')), '203.0.113.5'); // cloudflared pointed at the LAN address
  assert.equal(clientIp(fake('192.168.1.9', '203.0.113.5')), '203.0.113.5'); // TRUSTED_PROXIES
  assert.equal(clientIp(fake('::ffff:192.168.1.50', '203.0.113.5')), '192.168.1.50'); // anyone else on the LAN
  assert.equal(clientIp(fake('127.0.0.1')), '127.0.0.1');
});

test('signup: a body that is not an object is a 400', async () => {
  for (const body of ['null', '5', '"x"', 'not json']) {
    const r = await fetch(`${base}/api/signup?k=guest1`, { method: 'POST', body });
    assert.equal(r.status, 400, body);
  }
});

test('signup: a name cannot become a spreadsheet formula, and the host still sees it as typed', async () => {
  const names = ['=HYPERLINK("http://x","hi")', '+1', '-2', '@cmd', 'Sam'];
  for (const name of names) {
    const r = await fetch(`${base}/api/signup?k=guest1`, { method: 'POST', body: JSON.stringify({ name, phone: '5551234567' }) });
    assert.equal(r.status, 200);
  }
  const cells = fs.readFileSync(process.env.GUESTS_FILE, 'utf8').trim().split('\n').slice(1).map((l) => l.split(',')[1]);
  for (const cell of cells) assert.doesNotMatch(cell, /^"[=+\-@]/);
  const { guests } = await (await fetch(`${base}/api/host/guests?k=host1`)).json();
  assert.deepEqual(guests.map((g) => g.name), names);
});

test('a print goes from a phone to the printer and is marked done', async () => {
  const tiles = Buffer.alloc(640, 0x55);
  const sent = await (await fetch(`${base}/api/print?k=guest1`, { method: 'POST', body: tiles })).json();

  const next = await fetch(`${base}/device/next`, { headers: { 'X-Device-Key': 'device1' } });
  assert.equal(next.status, 200);
  assert.equal(next.headers.get('x-job-id'), sent.id);
  assert.deepEqual(Buffer.from(await next.arrayBuffer()), tiles);

  await fetch(`${base}/device/done?id=${sent.id}&ok=1`, { method: 'POST', headers: { 'X-Device-Key': 'device1' } });
  const job = await (await fetch(`${base}/api/job/${sent.id}?k=guest1`)).json();
  assert.equal(job.state, 'done');
});

// Last, because it locks this test's own address out.
test('ten wrong codes lock an address out', async () => {
  const codes = [];
  for (let i = 0; i < 11; i++) codes.push((await fetch(`${base}/api/info?k=wrong${i}`)).status);
  assert.deepEqual(codes, [...Array(10).fill(403), 429]);
});

test('server.js reads the .env beside it', { skip: !process.loadEnvFile && 'needs Node 20.12' }, async () => {
  const copy = path.join(dir, 'copy');
  fs.mkdirSync(path.join(copy, 'public'), { recursive: true });
  for (const f of ['server.js', 'public/themes.js']) fs.copyFileSync(path.join(__dirname, '..', f), path.join(copy, f));
  fs.writeFileSync(path.join(copy, '.env'), 'GUEST_KEY=a\nDEVICE_KEY=b\nHOST=127.0.0.1\nPORT=0\n');

  // Only what Node needs to start: nothing the relay reads is inherited.
  const env = { PATH: process.env.PATH, SystemRoot: process.env.SystemRoot };
  const child = spawn(process.execPath, ['server.js'], { cwd: copy, env });
  try {
    const first = await new Promise((done) => {
      child.stdout.once('data', (d) => done(String(d)));
      child.stderr.once('data', (d) => done(String(d)));
    });
    assert.match(first, /listening on 127\.0\.0\.1/);
  } finally {
    const gone = new Promise((done) => child.once('exit', done));
    child.kill();
    await gone;
  }
});
