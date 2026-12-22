// Party themes, shared by the guest page, the party wall and the relay (which checks theme ids and fills in defaults).
// One list, three readers. The host picks one in the host panel; the relay keeps the choice in theme.json.
//
// Each theme has:
//   page:  title letter colors for the light guest page (the letters get a dark shadow, so mid and dark shades read best)
//   wall:  brighter title colors for the dark party wall
//   fx:    the background particles: shape (dot, square, confetti, petal, leaf, bubble or none), dir (fall or rise),
//          colors for the page and the wall; wallShape when the wall draws a different shape
//   headline, strip, hint: what an empty box in the host panel falls back to
//   home, gallery, nobody: smaller bits of guest page text that go with the theme
(function (root) {
  'use strict';

  var LIST = [
    { id: 'christmas', name: 'Christmas', headline: 'CHRISTMAS 2026', strip: 'HO HO', hint: 'No code, no presents.',
      page: ['#b3202a', '#1f6b3a', '#b8860b'], wall: ['#ee4b52', '#4fc470', '#f3c33a'],
      fx: { shape: 'dot', wallShape: 'square', dir: 'fall', page: ['#fff'], outline: '#9fb3a8',
        wall: ['#606258', 'rgba(238,75,82,.55)', '#606258', 'rgba(79,196,112,.55)', '#606258', 'rgba(243,195,58,.55)', '#606258'] },
      home: 'Take Christmas home', gallery: 'THE NICE LIST', nobody: 'Nothing yet. Somebody has to be first down the chimney.' },

    { id: 'newyear', name: 'New Year\'s Eve', headline: 'HAPPY NEW YEAR', strip: 'CHEERS', hint: 'No code, no countdown.',
      page: ['#a87b0a', '#5c6670', '#2b2b3a'], wall: ['#f3c33a', '#d9dde3', '#ffe08a'],
      fx: { shape: 'confetti', dir: 'fall', page: ['#d4a017', '#9aa3ad', '#2b2b3a', '#e8c766'], wall: ['#f3c33a', '#d9dde3', '#ffffff', '#c9a227'] },
      home: 'Take the night home', gallery: 'TONIGHT\'S PRINTS', nobody: 'Nothing yet. Somebody has to go first.' },

    { id: 'birthday', name: 'Birthday', headline: 'HAPPY BIRTHDAY', strip: 'YAY!', hint: 'No code, no cake.',
      page: ['#cf2f3a', '#d66b00', '#2f8f3a', '#1f6fb8', '#8a3fb8'], wall: ['#ff5a5f', '#ffa630', '#4fc470', '#4aa8ff', '#c77dff'],
      fx: { shape: 'confetti', dir: 'fall', page: ['#ef476f', '#ffd166', '#06d6a0', '#118ab2', '#9b5de5'], wall: ['#ff5a5f', '#ffd166', '#4fc470', '#4aa8ff', '#c77dff'] },
      home: 'Take the party home', gallery: 'PARTY PRINTS', nobody: 'Nothing yet. Somebody has to go first.' },

    { id: 'wedding', name: 'Wedding', headline: 'JUST MARRIED', strip: 'I DO', hint: 'Ask the happy couple for the code.',
      page: ['#c0566e', '#a07818', '#8a6a5c'], wall: ['#f4a6b6', '#e9c46a', '#fff4e0'],
      fx: { shape: 'petal', dir: 'fall', page: ['#e8a0b0', '#f2c4ce', '#d9b46a', '#fff'], outline: '#d9b8be', wall: ['#f4a6b6', '#ffd6de', '#e9c46a', '#fff4e0'] },
      home: 'Take the day home', gallery: 'THE GUEST BOOK', nobody: 'Nothing yet. Somebody has to sign the guest book first.' },

    { id: 'halloween', name: 'Halloween', headline: 'HAPPY HALLOWEEN', strip: 'BOO', hint: 'No code, no candy.',
      page: ['#d4570b', '#6b2fa0', '#3f8a12'], wall: ['#ff8c1a', '#b26bff', '#8fe33a'],
      fx: { shape: 'leaf', dir: 'fall', page: ['#d4570b', '#a0522d', '#c98a1a', '#6b2fa0'], wall: ['#ff8c1a', '#c0703a', '#e0a030', '#b26bff'] },
      home: 'Take the spooks home', gallery: 'THE CRYPT', nobody: 'Nothing yet. Somebody has to be brave first.' },

    { id: 'gamenight', name: 'Game night', headline: 'GAME NIGHT', strip: '1UP', hint: 'Insert code to continue.',
      page: ['#0f380f', '#306230', '#6f8c0a'], wall: ['#9bbc0f', '#8bac0f', '#c4e06a'],
      fx: { shape: 'square', dir: 'fall', page: ['#8bac0f', '#306230', '#9bbc0f'], wall: ['#306230', '#8bac0f', '#9bbc0f'] },
      home: 'Save your progress', gallery: 'HIGH SCORES', nobody: 'Nothing yet. Player one, press start.' },

    { id: 'babyshower', name: 'Baby shower', headline: 'BABY SHOWER', strip: 'HELLO', hint: 'Ask the host for the code.',
      page: ['#c45a7c', '#3f7fa8', '#4b9268', '#b08518'], wall: ['#ffb3c6', '#a2d2ff', '#b9fbc0', '#fde68a'],
      fx: { shape: 'bubble', dir: 'rise', page: ['#7fb3d5', '#e59ab0', '#8cc9a5', '#d9b45a'], wall: ['#a2d2ff', '#ffb3c6', '#b9fbc0', '#fde68a'] },
      home: 'Take the photos home', gallery: 'LITTLE PRINTS', nobody: 'Nothing yet. Somebody has to go first.' },

    { id: 'graduation', name: 'Graduation', headline: 'CLASS OF 2027', strip: 'CLASS OF', hint: 'Ask the graduate for the code.',
      page: ['#1f3a6b', '#a87b0a'], wall: ['#7aa2ff', '#f3c33a'],
      fx: { shape: 'confetti', dir: 'fall', page: ['#1f3a6b', '#d4a017', '#5a7bb5'], wall: ['#7aa2ff', '#f3c33a', '#ffffff'] },
      home: 'Take the photos home', gallery: 'THE YEARBOOK', nobody: 'Nothing yet. Somebody has to go first.' },

    { id: 'plain', name: 'Plain', headline: 'PARTY PRINTS', strip: 'PRINT', hint: 'Enter the code on the printer.',
      page: ['#1f5f3a', '#55635a'], wall: ['#f4f1e6', '#a8a898'],
      fx: { shape: 'none' },
      home: 'Take the photos home', gallery: 'PRINTS', nobody: 'Nothing yet. Somebody has to go first.' }
  ];

  var BY_ID = {};
  LIST.forEach(function (t) { BY_ID[t.id] = t; });
  var LIMITS = { headline: 24, strip: 8, hint: 60, zipName: 60 };

  // Saved settings (any of them blank) plus the preset, as what the pages show.
  function resolve(s) {
    s = s || {};
    var t = BY_ID[s.theme] || BY_ID.christmas;
    return {
      id: t.id, preset: t,
      headline: s.headline || t.headline,
      strip: s.strip || t.strip,
      hint: s.hint || t.hint
    };
  }

  // One span per character; spaces become gaps; --i counts letters only, so the hop ripples along the word.
  function titleHtml(text, colors) {
    var html = '', i = 0;
    String(text).split('').forEach(function (ch) {
      if (/\s/.test(ch)) { html += '<span class="gap"></span>'; return; }
      var safe = ch.replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; });
      html += '<span style="--i:' + i + ';--c:' + colors[i % colors.length] + '">' + safe + '</span>';
      i++;
    });
    return html;
  }

  // How much to shrink a title so it stays on one line: the width it needs in ems, against the width that fits.
  function titleFit(text, roomEm) {
    var em = 0;
    String(text).split('').forEach(function (ch) { em += /\s/.test(ch) ? 0.45 : 0.62; });
    return em > roomEm ? +(roomEm / em).toFixed(3) : 1;
  }

  // The background particles. o: { n, unit, scale, slow, drift, driftUnit, fall (vh), wall }. Cheap: a couple of dozen
  // elements, each moved by one CSS animation (keyframes "fx", which each page defines).
  function particlesHtml(theme, o) {
    var fx = theme.preset.fx, shape = (o.wall && fx.wallShape) || fx.shape;
    if (!shape || shape === 'none') return '';
    var colors = (o.wall ? fx.wall : fx.page) || ['#fff'];
    var rise = fx.dir === 'rise', html = '';
    function r(a, b) { return a + Math.random() * (b - a); }
    for (var k = 0; k < o.n; k++) {
      var c = colors[k % colors.length], s, w, h, css = '', spin = 0;
      if (shape === 'dot') { s = r(3, 8); w = h = s; css = 'border-radius:50%;background:' + c + (fx.outline && !o.wall ? ';box-shadow:0 0 0 1px ' + fx.outline : ''); }
      else if (shape === 'square') { s = r(3, 7); w = h = s; css = 'background:' + c; }
      else if (shape === 'confetti') { w = r(5, 9); h = w * 0.45; css = 'background:' + c; spin = r(360, 900) * (Math.random() < 0.5 ? -1 : 1); }
      else if (shape === 'petal') { w = r(7, 11); h = w * 0.62; css = 'border-radius:50% 50% 50% 50%/60% 60% 40% 40%;background:' + c + (fx.outline && !o.wall ? ';box-shadow:0 0 0 1px ' + fx.outline : ''); spin = r(120, 360) * (Math.random() < 0.5 ? -1 : 1); }
      else if (shape === 'leaf') { w = r(8, 12); h = w * 0.6; css = 'border-radius:0 100%;background:' + c; spin = r(180, 540) * (Math.random() < 0.5 ? -1 : 1); }
      else if (shape === 'bubble') { s = r(6, 14); w = h = s; css = 'border-radius:50%;border:' + (o.wall ? '.15rem' : '1.5px') + ' solid ' + c + ';opacity:.75'; }
      else return '';
      var t = r(7, 16) * o.slow;
      html += '<i style="--x:' + r(0, 100).toFixed(1) + '%;width:' + (w * o.scale).toFixed(2) + o.unit + ';height:' + (h * o.scale).toFixed(2) + o.unit +
        ';--t:' + t.toFixed(1) + 's;--d:-' + r(0, t).toFixed(1) + 's;--w:' + r(-o.drift, o.drift).toFixed(1) + o.driftUnit +
        ';--y:' + (rise ? '-' + (o.fall + 10) : o.fall) + 'vh' + ';--r:' + spin.toFixed(0) + 'deg;' + (rise ? 'top:auto;bottom:-24px;' : '') + css + '"></i>';
    }
    return html;
  }

  var api = { list: LIST, byId: BY_ID, limits: LIMITS, resolve: resolve, titleHtml: titleHtml, titleFit: titleFit, particlesHtml: particlesHtml };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.THEMES = api;
})(this);
