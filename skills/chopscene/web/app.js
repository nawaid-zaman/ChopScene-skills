/* ChopScene front end - plain JavaScript, no build step. */
'use strict';

/* replaceChildren() turns null into the text "null"; skip empty children instead. */
const _replace = Element.prototype.replaceChildren;
Element.prototype.replaceChildren = function (...kids) { return _replace.apply(this, kids.flat().filter(k => k != null && k !== false)); };

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k === 'html') el.innerHTML = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'style' && typeof v === 'object') Object.assign(el.style, v);
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid.nodeType ? kid : document.createTextNode(kid));
  return el;
}

const ICON = {
  upload: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V4m0 0-4 4m4-4 4 4M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"/></svg>',
  x: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  panelL: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="4.5" width="17" height="15" rx="3"/><path d="M9.5 4.5v15"/></svg>',
  trash: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1l1-12M9 7V4h6v3"/></svg>',
  check: '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5L20 7"/></svg>',
  link: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3A4 4 0 0 0 11 18.7l1-1"/></svg>',
  gear: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z"/></svg>',
  plus: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
  play: '<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5v13l11-6.5z"/></svg>',
  folder: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 7a2 2 0 0 1 2-2h4l2 2.5h7a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/></svg>',
  download: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v12m0 0-4-4m4 4 4-4M5 20h14"/></svg>',
  edit: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20h4L19 9a2.1 2.1 0 0 0-3-3L5 17z"/></svg>',
};

/* ---------------------------------------------------------------- format previews */
let gid = 0;
function preview(id) {
  const g = `g${++gid}`;
  const grad = (a, b) => `<defs><linearGradient id="${g}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient></defs>`;
  const bar = (x, y, w, c = '#fff', o = 1, hh = 2.6) => `<rect x="${x}" y="${y}" width="${w}" height="${hh}" rx="${hh / 2}" fill="${c}" opacity="${o}"/>`;
  const vid = '#46567c';
  const body = {
    signature: `<rect width="54" height="96" fill="#141417"/><rect x="6" y="9" width="15" height="4.5" rx="2" fill="#f5a524"/>${bar(6, 20, 32, '#dcdce2')}${bar(6, 25, 22, '#dcdce2')}
      <rect x="6" y="33" width="42" height="42" rx="2" fill="${vid}"/>${bar(15, 81, 24)}`,
    fullbleed: `${grad('#34476d', '#6a3f7a')}<rect width="54" height="96" fill="url(#${g})"/>${bar(12, 11, 30)}${bar(17, 16, 20)}${bar(10, 70, 34)}${bar(16, 76, 22)}`,
    blurframe: `${grad('#7c5a2f', '#2f4d7c')}<rect width="54" height="96" fill="url(#${g})" opacity=".55"/><rect y="33" width="54" height="30" fill="${vid}"/>${bar(11, 20, 32)}${bar(16, 25, 22)}${bar(12, 69, 30)}${bar(18, 74, 18)}`,
    cinema: `<rect width="54" height="96" fill="#000"/>${bar(6, 31, 42, '#f5a524', .9, 0.7)}<rect y="33" width="54" height="30" fill="${vid}"/>${bar(6, 65, 42, '#f5a524', .9, 0.7)}${bar(12, 20, 30, '#cfcfd6', .9, 1.8)}${bar(16, 24, 22, '#cfcfd6', .9, 1.8)}${bar(13, 72, 28, '#e8e8e8', .9, 2.4)}`,
    creator: `${grad('#2f4a6e', '#74407a')}<rect width="54" height="96" fill="url(#${g})"/>${bar(9, 42, 36, '#fff', 1, 6)}${bar(9, 42, 14, '#ffd400', 1, 6)}${bar(15, 51, 24, '#fff', 1, 6)}`,
    aurora: `${grad('#2b1466', '#0b4a7a')}<rect width="54" height="96" fill="url(#${g})"/>${bar(11, 24, 32)}${bar(16, 29, 22)}<rect x="5" y="36" width="44" height="26" rx="1.5" fill="${vid}" stroke="#fff" stroke-opacity=".35" stroke-width=".6"/><rect x="12" y="68" width="30" height="7" rx="3.5" fill="#000" opacity=".5"/>${bar(17, 70.2, 20, '#fff', 1, 2.6)}`,
  }[id] || '';
  return `<svg viewBox="0 0 54 96" xmlns="http://www.w3.org/2000/svg">${body}</svg>`;
}

/* ---------------------------------------------------------------- choosing a design */
const formatOf = id => S.cfg.formats.find(f => f.id === id) || S.cfg.formats[0];
const FAV_KEY = 'chopscene.favourites';
const favourites = () => { try { return JSON.parse(localStorage.getItem(FAV_KEY) || '[]').filter(id => S.cfg.formats.some(f => f.id === id)); } catch { return []; } };
function toggleFavourite(id) {
  const was = favourites();
  try { localStorage.setItem(FAV_KEY, JSON.stringify(was.includes(id) ? was.filter(x => x !== id) : [...was, id])); } catch { /* not kept */ }
}
/* the first six designs have a drawn picture, the others a small image */
const DRAWN = ['creator', 'fullbleed', 'blurframe', 'cinema', 'aurora', 'signature'];
const designPicture = id => DRAWN.includes(id) ? preview(id) : `<img src="/static/designs/${id}.webp" alt="" loading="lazy">`;
/* The designs in groups: a row of groups, and `draw(designs)` for the ones in the chosen group.
   The featured ones come first and are in their own group as well. */
function designGroups(current, draw) {
  const bar = h('div', { class: 'chips groups' });
  const featured = S.cfg.formats.filter(f => f.featured).sort((a, b) => a.featured - b.featured);
  let open = featured.includes(formatOf(current)) ? 'Featured' : formatOf(current).group;
  const paint = () => {
    const fav = favourites(), has = featured.length ? { Featured: featured } : {};
    for (const f of S.cfg.formats) (has[f.group] = has[f.group] || []).push(f);
    if (fav.length) has.Favourites = S.cfg.formats.filter(f => fav.includes(f.id));
    if (!has[open]) open = formatOf(current).group;
    bar.replaceChildren(...Object.keys(has).map(n => h('button', { class: 'chip' + (n === open ? ' on' : ''), onclick: () => { open = n; paint(); } }, n, h('i', {}, ' ' + has[n].length))));
    draw(has[open]);
  };
  const star = id => {
    const b = h('span', { class: 'star', role: 'button', tabindex: 0, html: '<svg viewBox="0 0 24 24"><path d="m12 3.2 2.7 5.6 6.1.8-4.5 4.2 1.1 6.1L12 17l-5.4 2.9 1.1-6.1-4.5-4.2 6.1-.8z"/></svg>' });
    const on = favourites().includes(id);
    b.classList.toggle('on', on);
    b.title = on ? 'Remove from favourites' : 'Add to favourites';
    b.setAttribute('aria-label', b.title);
    const click = e => { e.stopPropagation(); e.preventDefault(); toggleFavourite(id); paint(); };
    b.addEventListener('click', click);
    b.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') click(e); });
    return b;
  };
  return { bar, star, paint };
}

/* ---------------------------------------------------------------- helpers */
const fmtBytes = b => b > 1e9 ? (b / 1e9).toFixed(2) + ' GB' : (b / 1e6).toFixed(1) + ' MB';
const fmtTime = s => { s = Math.max(0, s); const m = Math.floor(s / 60); return `${m}:${(s - m * 60).toFixed(1).padStart(4, '0')}`; };
const fmtLeft = sec => {
  sec = Math.max(0, Math.round(sec));
  if (sec < 45) return 'less than a minute';
  if (sec < 5400) return `about ${Math.max(1, Math.round(sec / 60))} min`;
  const h = Math.floor(sec / 3600), m = Math.round((sec % 3600) / 60);
  return `about ${h}h ${m}m`;
};
const fmtShort = sec => { sec = Math.round(sec); const m = Math.floor(sec / 60); return m ? `${m}m ${String(sec % 60).padStart(2, '0')}s` : `${sec}s`; };
const fmtDur = s => { s = Math.round(s); const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60); return h ? `${h}h ${m}m` : m ? `${m} min ${s % 60}s` : `${s}s`; };
function parseTime(str) {
  str = String(str).trim();
  if (!str) return NaN;
  if (str.includes(':')) return str.split(':').reduce((a, p) => a * 60 + parseFloat(p), 0);
  return parseFloat(str);
}
function toast(msg, bad = false) {
  const t = h('div', { class: 'toast' + (bad ? ' bad' : '') }, msg);
  $('#toasts').append(t);
  setTimeout(() => t.remove(), bad ? 7000 : 3500);
}
async function api(url, opts = {}) {
  if (opts.json !== undefined) { opts.method = opts.method || 'POST'; opts.headers = { 'Content-Type': 'application/json' }; opts.body = JSON.stringify(opts.json); }
  const r = await fetch(url, opts);
  if (!r.ok) {
    let m = r.statusText;
    try { m = (await r.json()).detail || m; } catch { /* ignore */ }
    throw new Error(typeof m === 'string' ? m : JSON.stringify(m));
  }
  return r.json();
}

/* ---------------------------------------------------------------- state */
const REMEMBERED = JSON.parse(localStorage.getItem('chopscene.opts') || '{}');
if (!REMEMBERED.since) delete REMEMBERED.format;          // saved before Creator Pop became the default design: start with it once
const S = {
  cfg: null, jobs: [], job: null, jobId: null, file: null, link: null, linkUrl: '', linkTimer: null,
  upload: { busy: false, pct: 0 },
  opts: Object.assign({
    format: 'creator', clip_length: 'standard', whisper_model: 'small',
    language: 'en', captions: true, show_title: true, follow: true, enhance: 'better', outro: false, test_mode: false,
    video_type: 'other', video_note: '',
  }, REMEMBERED, { since: 2, video_note: '' }),   // the note belongs to one video: never restored
  drawer: null,   // { mode: 'edit'|'new', cid }
  timer: null,
};
const saveOpts = () => { localStorage.setItem('chopscene.opts', JSON.stringify({ ...S.opts, video_note: '' })); if (S.onOptsChange) S.onOptsChange(); };

/* ---------------------------------------------------------------- rail */
const RAIL_KEY = 'chopscene.rail';
S.railCollapsed = (() => { try { return localStorage.getItem(RAIL_KEY) === 'collapsed'; } catch { return false; } })();
const NARROW = matchMedia('(max-width:860px)');          // no room for the full menu: only its icons
function applyRail() {
  const app = document.querySelector('.app');
  if (app) app.classList.toggle('collapsed', S.railCollapsed || NARROW.matches);
}
NARROW.addEventListener('change', applyRail);
function toggleRail() {
  S.railCollapsed = !S.railCollapsed;
  try { localStorage.setItem(RAIL_KEY, S.railCollapsed ? 'collapsed' : 'open'); } catch { /* private mode */ }
  applyRail();
  renderRail();
}

function renderRail() {
  applyRail();
  const list = h('div', { class: 'plist' });
  if (!S.jobs.length) list.append(h('div', { class: 'empty-rail' }, 'Your projects will appear here.'));
  for (const j of S.jobs) {
    const item = h('div', { class: 'pitem' + (j.id === S.jobId ? ' on' : ''), title: j.name, onclick: () => go('#/p/' + j.id) },
      h('div', { class: 'pthumb', style: j.thumb ? { backgroundImage: `url(${j.thumb})` } : {} }, h('span', { class: 'dot pdot ' + j.status })),
      h('div', { class: 'pinfo' },
        h('div', { class: 'pname' }, j.name),
        h('div', { class: 'pmeta' }, h('span', { class: 'dot ' + j.status }),
          j.status === 'ready' ? `${j.clips} clip${j.clips === 1 ? '' : 's'}` : j.status === 'error' ? 'Stopped' : j.status === 'cancelled' ? 'Cancelled' : j.status === 'review' ? 'Waiting for your OK' : 'Working…')),
      h('button', { class: 'pdel', title: 'Delete project', html: ICON.trash, onclick: async e => {
        e.stopPropagation();
        if (!confirm(`Delete “${j.name}” and all its clips?`)) return;
        await api('/api/jobs/' + j.id, { method: 'DELETE' });
        if (S.jobId === j.id) go('#/new');
        refreshJobs();
      } }));
    list.append(item);
  }
  const collapsed = S.railCollapsed;
  $('#rail').replaceChildren(
    h('div', { class: 'brandrow' },
      h('div', { class: 'brand', title: 'New project', onclick: () => go('#/new') },
        h('img', { class: 'mark', src: '/static/logo/chopscene-symbol-on-dark.svg', alt: 'ChopScene' }),
        h('div', { class: 'lbl' }, h('img', { src: '/static/logo/chopscene-horizontal-on-dark.svg', alt: 'ChopScene' }), h('small', {}, 'Long video → short clips'))),
      h('button', { class: 'rail-toggle', title: collapsed ? 'Expand sidebar' : 'Collapse sidebar', 'aria-label': collapsed ? 'Expand sidebar' : 'Collapse sidebar',
        'aria-expanded': String(!collapsed), onclick: toggleRail, html: ICON.panelL })),
    h('button', { class: 'btn primary block newbtn', title: 'New project', onclick: () => go('#/new'), html: ICON.plus + '<span class="lbl">New project</span>' }),
    h('div', { class: 'rail-label lbl' }, 'Projects'),
    list,
    h('div', { class: 'rail-foot' },
      h('div', { class: 'claude', id: 'claude' }),
      h('button', { class: 'btn ghost block setbtn', title: 'I\'m done: Claude stops ChopScene', onclick: finish, html: ICON.check + '<span class="lbl">I\'m done</span>' }),
      h('button', { class: 'btn ghost block setbtn', title: 'Settings', onclick: openSettings, html: ICON.gear + '<span class="lbl">Settings</span>' })));
  paintClaude();
}

async function finish() {
  if (!S.claude.up) return toast('ChopScene has already stopped. You can close this page.');
  if (S.jobs.some(j => ['running', 'queued'].includes(j.status)) && !confirm('A video is still being worked on. Stop anyway? You can carry on with it later.')) return;
  try { await api('/api/claude/finish', { method: 'POST' }); toast('Claude will stop ChopScene. You can close this page.'); } catch (e) { toast(e.message, true); }
}

/* ---------------------------------------------------------------- is Claude there? */
S.claude = { up: true, connected: true, working: false };
const CLAUDE_BACK = 'Go to Claude Code and say “continue chopping”.';
async function askClaude() {
  let now;
  try { now = { up: true, ...await api('/api/claude') }; } catch { now = { up: false, connected: false, working: false }; }
  const changed = JSON.stringify(now) !== JSON.stringify(S.claude), back = now.up && !S.claude.up;
  S.claude = now;
  if (back) return location.reload();              // ChopScene was started again
  if (changed) { paintClaude(); if (S.job) renderProject(false); }
}
function paintClaude() {
  const el = $('#claude'); if (!el) return;
  const c = S.claude, text = !c.up ? 'ChopScene has stopped' : !c.connected ? 'Claude is not connected' : c.working ? 'Claude is working' : 'Claude is connected';
  el.className = 'claude' + (!c.connected ? ' off' : c.working ? ' busy' : '');
  el.title = c.connected ? text : `${text}. ${CLAUDE_BACK}`;
  el.replaceChildren(h('span', { class: 'dot' }), h('span', { class: 'lbl' }, text, c.connected ? null : h('small', {}, CLAUDE_BACK)));
}
function awayNote(why) {
  return h('div', { class: 'away' }, h('b', {}, S.claude.up ? 'Claude is not connected. ' : 'ChopScene has stopped. '), why + ' ' + CLAUDE_BACK);
}

async function refreshJobs() {
  try { S.jobs = await api('/api/jobs'); } catch { /* ignore */ }
  renderRail();
}

/* ---------------------------------------------------------------- router */
function go(hash) { if (location.hash === hash) route(); else location.hash = hash; }
window.addEventListener('hashchange', route);

async function route() {
  closeDrawer();
  const m = location.hash.match(/^#\/p\/(\w+)/);
  clearInterval(S.timer);
  if (m) {
    S.jobId = m[1];
    if (!S.jobs.some(j => j.id === S.jobId)) await refreshJobs();
    try { S.job = await api('/api/jobs/' + S.jobId); } catch (e) { toast(e.message, true); return go('#/new'); }
    renderProject(true);
    schedulePoll();
  } else {
    S.jobId = null; S.job = null;
    renderCreate();
  }
  renderRail();
}

/* ---------------------------------------------------------------- create view */
function seg(options, value, onpick, cls = '') {
  const box = h('div', { class: 'seg ' + cls });
  for (const o of options) {
    box.append(h('button', { class: o.id === value ? 'on' : '', onclick: () => { onpick(o.id); $$('button', box).forEach(b => b.classList.remove('on')); }, 'data-id': o.id },
      o.label, o.hint ? h('i', {}, o.hint) : null));
  }
  box.addEventListener('click', e => { const b = e.target.closest('button'); if (b) b.classList.add('on'); });
  return box;
}
function toggle(label, sub, key, afterChange) {
  const el = h('div', { class: 'tg' + (S.opts[key] ? ' on' : ''), onclick: () => {
    S.opts[key] = !S.opts[key]; el.classList.toggle('on', S.opts[key]); saveOpts(); afterChange && afterChange(S.opts[key]);
  } }, h('div', {}, h('b', {}, label), h('span', {}, sub)), h('div', { class: 'sw' }));
  return el;
}

function renderCreate() {
  const cfg = S.cfg;
  const wrap = h('div', { class: 'wrap' });
  wrap.append(
    h('h1', { html: 'Turn one long video into <em>clips people watch.</em>' }),
    h('p', { class: 'lede' }, 'Drop in a podcast or interview. Claude finds the best moments and names them; ChopScene cuts them and adds captions in the design you pick.'));

  /* source: upload on the left, link on the right */
  const input = h('input', { type: 'file', accept: 'video/*,.mkv', style: { display: 'none' }, onchange: e => pick(e.target.files[0]) });
  const drop = h('div', { class: 'drop' });
  const paintDrop = () => {
    drop.classList.toggle('chosen', !!S.file);
    if (S.file) {
      drop.replaceChildren(h('div', { class: 'file' },
        h('div', { class: 'ic', html: ICON.upload }),
        h('div', {}, h('div', { class: 'fn' }, S.file.name), h('div', { class: 'fs' }, fmtBytes(S.file.size))),
        h('button', { class: 'btn ghost sm x', html: ICON.x + ' Remove', onclick: e => { e.stopPropagation(); S.file = null; paintDrop(); paintGo(); } })));
    } else {
      drop.replaceChildren(h('div', {}, h('div', { class: 'ic', html: ICON.upload }), h('b', {}, 'Drop a video here'), h('p', {}, 'or click to browse · MP4, MOV, MKV, AVI, WEBM')));
    }
  };
  function pick(f) {
    if (!f) return;
    S.file = f; S.link = null; S.fileDuration = null; paintDrop(); paintLink(); paintGo(); refreshEstimate();
    const v = document.createElement('video'), url = URL.createObjectURL(f);
    v.preload = 'metadata';
    v.onloadedmetadata = () => { if (S.file === f && isFinite(v.duration)) { S.fileDuration = v.duration; refreshEstimate(); } URL.revokeObjectURL(url); };
    v.onerror = () => URL.revokeObjectURL(url);
    v.src = url;
  }
  drop.addEventListener('click', () => input.click());
  drop.addEventListener('dragover', e => { e.preventDefault(); drop.classList.add('over'); });
  drop.addEventListener('dragleave', () => drop.classList.remove('over'));
  drop.addEventListener('drop', e => { e.preventDefault(); drop.classList.remove('over'); pick(e.dataTransfer.files[0]); });

  const linkCard = h('div', { class: 'linkcard' });
  const urlInp = h('input', { class: 'inp', placeholder: 'https://www.youtube.com/watch?v=…', spellcheck: 'false', value: S.linkUrl || '',
    onkeydown: e => { if (e.key === 'Enter') fetchLink(); },
    oninput: () => { S.linkUrl = urlInp.value; if (/^https?:\/\/\S+\.\S+/.test(urlInp.value.trim())) { clearTimeout(S.linkTimer); S.linkTimer = setTimeout(fetchLink, 600); } } });
  const fetchBtn = h('button', { class: 'btn ghost', onclick: fetchLink }, 'Fetch');
  const linkMsg = h('div', { class: 'hint bad', style: { display: 'none' } });
  const linkBody = h('div', { class: 'lbody' });
  const QHINT = hgt => hgt <= 480 ? 'Small and quick, but soft when it fills a phone screen.'
    : hgt <= 720 ? 'Sharp enough for Signature, Blur Frame, Cinema and Aurora.'
    : hgt <= 1080 ? 'Recommended if you plan to use Full Bleed or Creator Pop, which crop into the frame.'
    : 'Very large download and slow to process. The finished clips are 1080 wide, so this is rarely needed.';
  async function fetchLink() {
    const url = urlInp.value.trim();
    if (!url) return;
    clearTimeout(S.linkTimer);
    fetchBtn.disabled = true; fetchBtn.textContent = 'Looking…'; linkMsg.style.display = 'none';
    try {
      const info = await api('/api/link/info', { json: { url } });
      const opts = info.qualities.filter(q => q.height <= 1080);
      const pickQ = (opts[0] || info.qualities[info.qualities.length - 1]).height;  // default: 1080p, or the best below it
      S.link = { info, height: pickQ }; S.file = null;
      paintDrop(); paintLink(); paintGo(); refreshEstimate();
    } catch (e) {
      S.link = null; linkMsg.textContent = e.message; linkMsg.style.display = ''; paintLink(); paintGo();
    } finally { fetchBtn.disabled = false; fetchBtn.textContent = 'Fetch'; }
  }
  function paintLink() {
    linkCard.classList.toggle('chosen', !!S.link);
    if (!S.link) { linkBody.replaceChildren(); return; }
    const { info, height } = S.link;
    const chips = h('div', { class: 'chips' }, info.qualities.map(q => h('button', { class: 'chip q' + (q.height === height ? ' on' : ''), onclick: () => { S.link.height = q.height; paintLink(); refreshEstimate(); } },
      q.label, q.size ? h('i', {}, ' ~' + fmtBytes(q.size)) : null)));
    const best = info.qualities.length ? info.qualities[0].height : 0;
    linkBody.replaceChildren(
      h('div', { class: 'vprev' },
        info.thumbnail ? h('img', { src: info.thumbnail, alt: '', referrerpolicy: 'no-referrer' }) : null,
        h('div', {}, h('div', { class: 'vt' }, info.title), h('div', { class: 'vs' }, [info.channel, info.duration ? fmtDur(info.duration) : ''].filter(Boolean).join(' · ')))),
      h('div', { class: 'lab', style: { marginTop: '16px' } }, 'Download quality', height === best ? h('span', { style: { color: 'var(--dim)', textTransform: 'none', letterSpacing: 0 } }, 'highest available') : null),
      chips,
      h('div', { class: 'hint' }, QHINT(height)));
  }
  linkCard.append(
    h('div', { class: 'lhead' }, h('div', { class: 'ic', html: ICON.link }), h('div', {}, h('b', {}, 'Or paste a YouTube link'), h('p', {}, 'We download it for you. You pick the quality.'))),
    h('div', { class: 'row', style: { marginTop: '14px' } }, urlInp, fetchBtn), linkMsg, linkBody);
  paintDrop(); paintLink();
  wrap.append(h('div', { class: 'sources' }, drop, linkCard), input);

  /* formats */
  const fgrid = h('div', { class: 'formats' });
  const groups = designGroups(S.opts.format, list => fgrid.replaceChildren(...list.map(f => {
    const card = h('button', { class: 'fcard' + (S.opts.format === f.id ? ' on' : ''), onclick: () => {
      S.opts.format = f.id; saveOpts(); $$('.fcard', fgrid).forEach(c => c.classList.toggle('on', c.dataset.id === f.id));
    }, 'data-id': f.id, html: `<span class="tick">${ICON.check}</span>${designPicture(f.id)}<b>${f.name}</b><span>${f.tagline}</span>` });
    card.append(groups.star(f.id));
    return card;
  })));
  groups.paint();
  wrap.append(h('div', { class: 'section' }, h('div', { class: 'sec-title' }, h('h2', {}, 'Design'), h('span', {}, 'How every finished clip looks. You can change it later, per clip or for all.')), groups.bar, fgrid));

  /* options */
  const trailToggle = () => cfg.trailing.available
    ? toggle('Trailing video', 'Add your own video to the end of every clip', 'outro')
    : h('div', { class: 'tg', onclick: openSettings }, h('div', {}, h('b', {}, 'Trailing video'), h('span', {}, 'Off. Add your own video in Settings first')), h('div', { class: 'sw' }));

  const langSel = h('select', { onchange: e => { S.opts.language = e.target.value; saveOpts(); } },
    h('option', { value: 'en', selected: S.opts.language === 'en' }, 'English'),
    h('option', { value: 'auto', selected: S.opts.language === 'auto' }, 'Auto-detect'));

  /* what kind of video: a hint for Claude */
  const types = cfg.video_types || [];
  if (!types.some(t => t.id === S.opts.video_type)) S.opts.video_type = 'other';
  const typeHint = h('div', { class: 'hint' });
  const paintType = () => { const t = types.find(x => x.id === S.opts.video_type); typeHint.textContent = t ? t.about : ''; };
  const typeSel = h('select', { onchange: e => { S.opts.video_type = e.target.value; saveOpts(); paintType(); } },
    ...types.map(t => h('option', { value: t.id, selected: t.id === S.opts.video_type }, t.label)));
  const noteMax = cfg.note_max || 300;
  const noteCount = h('span', { class: 'count' });
  const noteBox = h('textarea', { class: 'inp note', rows: 2, maxlength: noteMax, value: S.opts.video_note || '',
    placeholder: 'Optional: anything Claude should know, e.g. "interview with a chef about street food"',
    oninput: e => { S.opts.video_note = e.target.value; noteCount.textContent = `${e.target.value.length}/${noteMax}`; saveOpts(); } });
  noteBox.value = S.opts.video_note || '';
  if (noteBox.value) noteCount.textContent = `${noteBox.value.length}/${noteMax}`;
  paintType();

  wrap.append(h('div', { class: 'section' }, h('div', { class: 'opts' },
    h('div', { class: 'card opt' }, h('h3', {}, 'Clip length'),
      seg(cfg.clip_lengths, S.opts.clip_length, id => { S.opts.clip_length = id; saveOpts(); }, 'tall'),
      h('div', { class: 'hint' }, 'Claude aims for clips inside this range.')),
    h('div', { class: 'card opt' }, h('h3', {}, 'What kind of video is it?', noteCount),
      typeSel, h('div', { style: { marginTop: '10px' } }, noteBox), typeHint),
    h('div', { class: 'card opt' }, h('h3', {}, 'Transcription quality'),
      seg(cfg.whisper_models, S.opts.whisper_model, id => { S.opts.whisper_model = id; saveOpts(); }, 'tall'),
      h('div', { style: { marginTop: '12px' } }, langSel),
      h('div', { class: 'hint' }, 'Bigger is more accurate but slower. Captions use this transcript.')),
    h('div', { class: 'card opt' }, h('h3', {}, 'Video quality'),
      seg([{ id: 'better', label: 'Better', hint: 'sharper' }, { id: 'standard', label: 'Standard', hint: 'faster' }],
        S.opts.enhance, id => { S.opts.enhance = id; saveOpts(); }, 'tall'),
      h('div', { class: 'hint' }, 'Better resizes with a finer filter and keeps more detail when saving, about 1.2 times slower and files roughly twice as big. Standard is the quick, smaller version.')),
    h('div', { class: 'card opt' }, h('h3', {}, 'Finishing'),
      h('div', { class: 'toggles' },
        toggle('Captions', 'Burn subtitles into every clip', 'captions'),
        toggle('Title', 'Show the title Claude wrote', 'show_title'),
        toggle('Follow the speaker', 'Keep them in frame when a design crops the video', 'follow'),
        trailToggle(),
        toggle('Test run', `Only look at the first ${cfg.test_minutes} minutes, make 1 clip`, 'test_mode'))))));

  /* go */
  const goBtn = h('button', { class: 'btn primary', onclick: start }, 'Chop');
  const bar = h('div', { class: 'bar', style: { display: 'none' } }, h('i'));
  const note = h('span', { class: 'hint', style: { margin: 0 } });
  const estLine = h('div', { class: 'estimate' });
  let estTimer = null, estSeq = 0;
  function refreshEstimate() {
    clearTimeout(estTimer);
    estTimer = setTimeout(async () => {
      if (!estLine.isConnected) return;
      const duration = S.file ? S.fileDuration : S.link ? S.link.info.duration : null;
      if (!duration) { estLine.replaceChildren(); return; }
      const seq = ++estSeq;
      const o = { ...S.opts };
      const q = S.link && (S.link.info.qualities.find(x => x.height === S.link.height) || {});
      try {
        const e = await api('/api/estimate', { json: { duration, options: o, size: q && q.size ? q.size : null } });
        if (seq !== estSeq) return;
        const names = { download: 'Download', transcribe: 'Listening', analyze: 'Claude picks', render: 'Making clips', check: 'Claude checks' };
        const parts = Object.entries(e.stages).filter(([, v]) => v.est >= 3).map(([k, v]) => `${names[k]} ${fmtShort(v.est)}`);
        estLine.replaceChildren(
          h('div', {}, h('b', {}, 'Estimated time on this computer: '), h('span', { class: 'acc' }, fmtLeft(e.total)),
            h('small', {}, ` · about ${e.clips} clip${e.clips === 1 ? '' : 's'}`)),
          h('div', { class: 'hint' }, parts.join(' · ') + (e.learned ? '' : '. A first guess: it gets more accurate as ChopScene learns how fast this computer is.')));
      } catch { estLine.replaceChildren(); }
    }, 350);
  }
  S.onOptsChange = refreshEstimate;
  function paintGo() {
    goBtn.disabled = !(S.file || S.link) || S.upload.busy;
    note.textContent = !(S.file || S.link) ? 'Choose a video or paste a link to begin.' : S.cfg.ask_first ? 'You see the moments Claude picked before any clip is made.' : '';
  }
  async function start() {
    if (!S.file && !S.link) return;
    const o = { ...S.opts };
    S.upload = { busy: true, pct: 0 }; paintGo();
    cancelBtn.style.display = '';
    const fd = new FormData();
    fd.append('options', JSON.stringify(o));
    if (S.link) {
      fd.append('url', S.link.info.url); fd.append('quality', S.link.height);
      fd.append('title', S.link.info.title); fd.append('duration', S.link.info.duration || 0);
      goBtn.textContent = 'Starting…';
    } else {
      fd.append('file', S.file); bar.style.display = ''; goBtn.textContent = 'Uploading…';
    }
    try {
      const job = await new Promise((res, rej) => {
        const x = new XMLHttpRequest();
        S.xhr = x;
        x.open('POST', '/api/jobs');
        x.upload.onprogress = e => { if (e.lengthComputable) $('i', bar).style.width = (e.loaded / e.total * 100) + '%'; };
        x.onload = () => { let b = {}; try { b = JSON.parse(x.responseText); } catch { /* */ } x.status < 300 ? res(b) : rej(new Error(b.detail || 'Could not start')); };
        x.onerror = () => rej(new Error('Could not reach the ChopScene server.'));
        x.onabort = () => rej(Object.assign(new Error('Upload cancelled.'), { aborted: true }));
        x.send(fd);
      });
      S.file = null; S.link = null; S.linkUrl = ''; S.upload.busy = false;
      S.opts.video_note = '';      // the note was about this video only
      await refreshJobs();
      go('#/p/' + job.id);
    } catch (e) {
      S.upload.busy = false; S.xhr = null; cancelBtn.style.display = 'none'; bar.style.display = 'none'; goBtn.textContent = 'Chop'; paintGo();
      toast(e.message, !e.aborted);
    }
  }
  paintGo();
  const cancelBtn = h('button', { class: 'btn ghost', style: { display: 'none' }, onclick: () => S.xhr && S.xhr.abort() }, 'Cancel');
  wrap.append(h('div', { class: 'go' }, goBtn, cancelBtn, bar, note), estLine);
  refreshEstimate();
  $('#main').replaceChildren(wrap);
  $('#main').scrollTop = 0;
}

/* ---------------------------------------------------------------- project view */
const BUSY = c => c.status === 'queued' || c.status === 'rendering';
const WRITING = c => !!c.post && c.post.status === 'writing';

function renderProject(fresh) {
  const j = S.job;
  let wrap = $('.proj');
  if (fresh || !wrap) {
    wrap = h('div', { class: 'wrap proj' },
      h('div', { class: 'phead' }, h('div', {}, h('h1', { id: 'pname' }), h('div', { class: 'pm', id: 'pmeta' })), h('div', { class: 'row', id: 'pacts' })),
      h('div', { id: 'progress' }), h('div', { id: 'review' }), h('div', { id: 'unfinished' }), h('div', { id: 'stylebar' }), h('div', { class: 'grid', id: 'grid' }));
    $('#main').replaceChildren(wrap);
    $('#main').scrollTop = 0;
  }
  $('#pname').textContent = j.name;
  const opt = j.options, fmtName = id => (S.cfg.formats.find(f => f.id === id) || {}).name || id;
  $('#pmeta').replaceChildren(
    h('span', { class: 'pill' }, h('span', { class: 'dot ' + j.status }), j.status === 'ready' ? 'Ready' : j.status === 'error' ? 'Stopped' : j.status === 'cancelled' ? 'Cancelled' : j.status === 'review' ? 'Waiting for your OK' : 'Working'),
    j.source.duration ? h('span', {}, fmtDur(j.source.duration) + ' source') : null,
    j.link ? h('span', { class: 'pill' }, j.link.height ? j.link.height + 'p link' : 'Link') : null,
    opt.test_mode ? h('span', { class: 'pill' }, 'Test run') : null,
    null);

  $('#pacts').replaceChildren(
    j.published && j.published.length ? h('button', { class: 'btn ghost', html: ICON.folder + ' Open folder', onclick: async () => { try { await api(`/api/jobs/${j.id}/open`, { method: 'POST' }); } catch (e) { toast(e.message, true); } } }) : null,
    j.status === 'ready' && j.clips.some(BUSY) ? h('button', { class: 'btn ghost', html: ICON.x + ' Cancel renders', onclick: () => cancelJob(j.id, 'Cancel all renders in this project?') }) : null,
    j.status === 'ready' ? h('button', { class: 'btn ghost', html: ICON.plus + ' Add a clip', onclick: () => openDrawer({ mode: 'new' }) }) : null);

  /* progress */
  const prog = $('#progress');
  if (j.status === 'ready' || j.status === 'review') prog.replaceChildren();
  else {
    const idx = S.cfg.stages.findIndex(s => s.id === j.stage);
    const pct = Math.round(j.progress * 100);
    const halted = j.status === 'error' || j.status === 'cancelled';
    const eta = j.eta && j.eta.stages ? j.eta : null;
    const caption = sid => {
      const e = eta && eta.stages[sid];
      if (!e || halted) return '';
      if (e.state === 'done') return e.actual != null && e.actual >= 1 ? fmtShort(e.actual) : '';
      if (e.state === 'now') return e.elapsed != null && e.elapsed >= 3 ? fmtShort(e.elapsed) : '';
      return e.est >= 5 ? '~' + fmtShort(e.est) : '';
    };
    const steps = h('div', { class: 'steps' }, S.cfg.stages.map((s, i) => h('div', { class: 'step ' + (i < idx || (j.status === 'ready') ? 'done' : i === idx ? (halted ? '' : 'now') : '') },
      h('i'), s.label, h('em', {}, caption(s.id)))));
    const left = eta && !halted && j.status === 'running' && eta.remaining != null
      ? (S.job && j.progress < 0.02 && !eta.learned ? 'estimating the time…' : fmtLeft(eta.remaining) + ' left') : '';
    const card = h('div', { class: 'card prog' }, steps,
      h('div', { class: 'pbig' }, h('b', {}, j.status === 'error' ? 'Stopped' : j.status === 'cancelled' ? 'Cancelled' : pct + '%'),
        h('span', {}, j.message || '', left ? h('span', { class: 'left' }, ' · ' + left) : null)),
      h('div', { class: 'bar' + (!halted && ((j.stage === 'download' && j.progress < 0.004) || (j.stage === 'transcribe' && j.progress < 0.125)) ? ' ind' : '') }, h('i', { style: { width: pct + '%' } })));
    if (j.status === 'error') card.append(h('div', { class: 'err' }, j.error, h('div', {}, h('button', { class: 'btn ghost sm', onclick: async () => {
      try { await api(`/api/jobs/${j.id}/retry`, { method: 'POST' }); refreshNow(); } catch (e) { toast(e.message, true); }
    } }, 'Resume'))));
    if (!S.claude.connected && (!S.claude.up || j.status === 'running' && ['analyze', 'check'].includes(j.stage)))
      card.append(awayNote(!S.claude.up ? 'Finished work is kept.' : j.stage === 'check' ? 'Your clips are ready in the folder; only the check is left.' : 'This step waits for Claude, and nothing is lost.'));
    if (j.status === 'running' && S.res) {
      const r = S.res;
      card.append(h('div', { class: 'resline' + (r.pressure ? ' warn' : '') },
        r.pressure ? 'Memory is tight, so ChopScene is slowing down to keep your computer responsive.'
          : `Your computer: ${r.cores} threads, ${r.ram_free_gb} GB RAM free` + (r.on_battery ? ', on battery' : '') + ` · ${r.mode === 'gentle' ? 'Gentle' : r.mode === 'max' ? 'Maximum' : 'Auto'} mode`));
    }
    if (j.status === 'running' || j.status === 'queued') {
      const cancelling = /Cancelling/.test(j.message || '');
      card.append(h('div', { class: 'cactions' }, h('button', { class: 'btn ghost sm danger', disabled: cancelling,
        onclick: () => cancelJob(j.id, 'Cancel this project? Work already finished (like the transcript) is kept, so you can resume later.') },
        cancelling ? 'Cancelling…' : 'Cancel')));
    }
    if (j.status === 'cancelled') {
      card.append(h('div', { class: 'cactions' },
        h('div', { class: 'note' }, 'You cancelled this project. Finished steps were kept.'),
        h('button', { class: 'btn ghost sm', onclick: async () => { try { await api(`/api/jobs/${j.id}/retry`, { method: 'POST' }); refreshNow(); } catch (e) { toast(e.message, true); } } }, 'Resume'),
        ' ',
        h('button', { class: 'btn ghost sm danger', onclick: async () => {
          if (!confirm('Delete this project and its files?')) return;
          try { await api(`/api/jobs/${j.id}`, { method: 'DELETE' }); await refreshJobs(); go('#/new'); } catch (e) { toast(e.message, true); }
        } }, 'Delete project')));
    }
    prog.replaceChildren(card);
  }
  paintReview(j);
  paintUnfinished(j);

  /* restyle bar: picking only highlights; nothing renders until the user confirms */
  const sb = $('#stylebar');
  if (j.clips.length && j.status === 'ready') {
    if (S.pendingJob !== j.id) { S.pending = {}; S.pendingJob = j.id; }
    const pend = S.pending || (S.pending = {});
    const key = `${opt.format}|${opt.captions}|${opt.show_title}|${opt.outro}|${JSON.stringify(pend)}|${j.clips.length}`;
    if (sb.dataset.key !== key) {
      sb.dataset.key = key;
      const val = k => (k in pend ? pend[k] : opt[k]);
      const toggle = (k, v) => { if (v === opt[k]) delete pend[k]; else pend[k] = v; renderProject(false); };
      const groupNames = [...new Set(S.cfg.formats.map(f => f.group))];
      const chips = h('select', { class: 'design-all' + ('format' in pend ? ' pend' : ''), 'aria-label': 'Design for all clips', onchange: e => toggle('format', e.target.value) },
        groupNames.map(n => h('optgroup', { label: n }, S.cfg.formats.filter(f => f.group === n).map(f => h('option', { value: f.id, selected: val('format') === f.id }, f.name)))));
      const tg = (label, k) => h('button', { class: 'chip' + (val(k) ? ' on' : '') + (k in pend ? ' pend' : ''), onclick: () => toggle(k, !val(k)) }, label);
      const bar = h('div', { class: 'card style-bar' }, h('span', { class: 'lbl' }, 'Design for all'), chips,
        h('div', { class: 'mini-tg' }, tg('Captions', 'captions'), tg('Title', 'show_title'), S.cfg.trailing.available ? tg('Trailing video', 'outro') : null));
      const kids = [bar];
      if (Object.keys(pend).length) {
        const names = [];
        if ('format' in pend) names.push(`the ${(S.cfg.formats.find(f => f.id === pend.format) || {}).name} design`);
        for (const [k, label] of [['captions', 'captions'], ['show_title', 'the title'], ['outro', 'the trailing video']])
          if (k in pend) names.push(`${k === 'outro' ? (pend[k] ? 'add' : 'leave out') : pend[k] ? 'show' : 'hide'} ${label}`);
        const n = j.clips.length;
        kids.push(h('div', { class: 'card confirm' },
          h('div', {}, h('b', {}, `Apply to all ${n} clip${n === 1 ? '' : 's'}?`),
            h('span', {}, `This re-renders every clip: ${names.length > 1 ? names.slice(0, -1).join(', ') + ' and ' + names[names.length - 1] : names[0]}. Rendering is slow, so only apply it if you mean it. You can cancel while it runs.`)),
          h('div', { class: 'row' },
            h('button', { class: 'btn ghost sm', onclick: () => { S.pending = {}; renderProject(false); } }, 'Not now'),
            h('button', { class: 'btn primary sm', onclick: async () => { const body = { ...pend }; S.pending = {}; await restyle(body); } }, `Apply to all ${n}`))));
      }
      sb.replaceChildren(...kids);
    }
  } else { sb.replaceChildren(); delete sb.dataset.key; }

  /* grid: keyed update so playing videos are never interrupted */
  const grid = $('#grid');
  const existing = new Map($$('.clip', grid).map(el => [el.dataset.id, el]));
  for (const c of j.clips.filter(c => c.status !== 'picked')) {
    let el = existing.get(c.id);
    if (!el) { el = buildCard(c); grid.append(el); }
    existing.delete(c.id);
    syncCard(el, c);
  }
  existing.forEach(el => el.remove());
  if (S.drawer && S.drawer.mode === 'edit') syncDrawer();
}

/* the moments Claude picked: keep, change, or ask for others. Nothing is made before the person says so. */
function paintReview(j) {
  const box = $('#review');
  if (j.status !== 'review') { if (box.dataset.key) { box.replaceChildren(); delete box.dataset.key; } return; }
  const key = JSON.stringify([j.id, j.note, j.clips.map(c => [c.id, c.start, c.end, c.title])]);
  if (box.dataset.key === key) return;                        // never disturb what is being typed
  const before = S.review && S.review.id === j.id ? S.review.rows : {};
  box.dataset.key = key;
  const rows = {};
  S.review = { id: j.id, rows };
  for (const c of j.clips) rows[c.id] = before[c.id] || { on: true, start: c.start, end: c.end, title: c.title };
  const on = () => Object.entries(rows).filter(([, r]) => r.on);
  const goBtn = h('button', { class: 'btn primary', onclick: send });
  const paintGo = () => { const n = on().length; goBtn.disabled = !n; goBtn.textContent = n ? `Make ${n} clip${n === 1 ? '' : 's'}` : 'Choose at least one'; };
  const card = c => {
    const r = rows[c.id];
    const pic = h('div', { class: 'pk-pic' });
    const paintPic = () => pic.replaceChildren(h('img', { src: `/api/jobs/${j.id}/frame.jpg?t=${(r.start + 1).toFixed(1)}&w=320`, alt: '' }), h('button', { class: 'pk-play', title: 'Listen to this moment', html: ICON.play, onclick: play }));
    function play() {
      const v = h('video', { controls: true, autoplay: true, playsinline: true, src: `/api/jobs/${j.id}/source#t=${r.start.toFixed(1)},${r.end.toFixed(1)}` });
      v.onerror = () => { paintPic(); toast('Your browser cannot play this kind of video, but ChopScene can still cut it.', true); };
      pic.replaceChildren(v);
    }
    const len = h('span', { class: 'pk-len' });
    const paintLen = () => { const d = r.end - r.start; len.textContent = d >= 3 ? `${Math.round(d)} s` : 'too short'; len.classList.toggle('bad', !(d >= 3)); };
    const time = k => {
      const inp = h('input', { class: 'inp pk-time', value: fmtTime(r[k]), 'aria-label': k === 'start' ? 'Start' : 'End', onchange: () => {
        const v = parseTime(inp.value);
        if (isFinite(v) && v >= 0 && v <= j.source.duration + 0.1) r[k] = Math.min(v, j.source.duration);
        inp.value = fmtTime(r[k]); paintLen(); paintPic();
      } });
      return inp;
    };
    const title = h('input', { class: 'inp pk-title', value: r.title, maxlength: 120, 'aria-label': 'Title', oninput: () => { r.title = title.value; } });
    const tick = h('button', { class: 'pk-tick' + (r.on ? ' on' : ''), role: 'checkbox', 'aria-checked': String(r.on), title: 'Keep this moment', html: ICON.check, onclick: () => {
      r.on = !r.on; tick.classList.toggle('on', r.on); tick.setAttribute('aria-checked', String(r.on)); el.classList.toggle('off', !r.on); paintGo();
    } });
    paintPic(); paintLen();
    const el = h('div', { class: 'card pk' + (r.on ? '' : ' off') }, tick, pic, h('div', { class: 'pk-body' }, title,
      h('div', { class: 'pk-times' }, time('start'), '→', time('end'), len),
      c.why ? h('p', { class: 'pk-why' }, c.why) : null, c.says ? h('p', { class: 'pk-says' }, '“' + c.says + '”') : null));
    return el;
  };
  async function send() {
    goBtn.disabled = true;
    try {
      await api(`/api/jobs/${j.id}/approve`, { json: { clips: on().map(([id, r]) => ({ id, start: r.start, end: r.end, title: r.title })) } });
      S.review = null; refreshNow();
    } catch (e) { toast(e.message, true); paintGo(); }
  }
  const wish = h('input', { class: 'inp', maxlength: 300, placeholder: 'Optional: what are you looking for? e.g. “funnier moments”', onkeydown: e => { if (e.key === 'Enter') others(); } });
  async function others() {
    try { await api(`/api/jobs/${j.id}/others`, { json: { keep: on().map(([id]) => id), wish: wish.value } }); refreshNow(); } catch (e) { toast(e.message, true); }
  }
  paintGo();
  box.replaceChildren(
    h('div', { class: 'pk-head' }, h('h2', {}, `Claude picked ${j.clips.length} moment${j.clips.length === 1 ? '' : 's'}`),
      h('p', {}, 'Untick what you do not want and change titles or times. Clips are made after you say so.')),
    j.note ? h('div', { class: 'away' }, j.note) : null,
    ...j.clips.map(card),
    h('div', { class: 'pk-go' }, goBtn, h('button', { class: 'btn ghost', onclick: () => cancelProject(j) }, 'Delete project')),
    h('div', { class: 'card pk-more' }, h('b', {}, 'Not what you wanted?'), h('p', {}, 'Claude looks for other moments. The ones you ticked stay in the list.'),
      h('div', { class: 'row' }, wish, h('button', { class: 'btn ghost', onclick: others }, 'Find others'))));
}
async function cancelProject(j) {
  if (!confirm('Delete this project and its files?')) return;
  try { await api(`/api/jobs/${j.id}`, { method: 'DELETE' }); await refreshJobs(); go('#/new'); } catch (e) { toast(e.message, true); }
}

/* the clips are there, but Claude was away when they should have been checked */
function paintUnfinished(j) {
  const box = $('#unfinished');
  const show = j.status === 'ready' && j.unchecked && S.cfg.check_clips, busy = j.clips.some(BUSY);
  const key = JSON.stringify([show, busy]);
  if (box.dataset.key === key) return;
  box.dataset.key = key;
  if (!show) return box.replaceChildren();
  box.replaceChildren(h('div', { class: 'card confirm unfinished' },
    h('div', {}, h('b', {}, 'Claude has not checked these clips'), h('span', {}, 'It was not connected when they were finished. They are ready to use as they are.')),
    h('div', { class: 'row' }, h('button', { class: 'btn primary sm', disabled: busy, onclick: async () => {
      try { await api(`/api/jobs/${j.id}/retry`, { method: 'POST' }); refreshNow(); } catch (e) { toast(e.message, true); } } }, 'Check them now'))));
}

async function restyle(body) {
  try {
    await api(`/api/jobs/${S.jobId}/restyle`, { json: body });
    toast('Re-rendering all clips…');
    refreshNow();
  } catch (e) { toast(e.message, true); }
}

function buildCard(c) {
  const v = h('video', { controls: true, playsinline: true, preload: 'metadata' });
  const ov = h('div', { class: 'ov' }, h('div', { class: 'spin' }), h('b', { class: 'ovt' }), h('p', { class: 'ovm' }), h('div', { class: 'bar' }, h('i')),
    h('button', { class: 'btn ghost sm rr', onclick: () => rerender(c.id) }, 'Try again'),
    h('button', { class: 'btn ghost sm cc', onclick: () => cancelClip(c.id) }, 'Cancel'));
  return h('article', { class: 'clip', 'data-id': c.id },
    h('div', { class: 'vwrap' }, v, ov, h('span', { class: 'fmt-tag' })),
    h('div', { class: 'cbody' }, h('div', { class: 'ctitle' }), h('div', { class: 'cmeta' }),
      h('div', { class: 'stale' }, 'Last change not rendered · ', h('a', { onclick: () => rerender(c.id) }, 'Render now')),
      h('div', { class: 'aiskip' }, 'Made without AI upscale. Open Edit to see why.'),
      h('div', { class: 'seen' }),
      h('div', { class: 'cbtns' },
        h('button', { class: 'btn ghost sm', html: ICON.edit + ' Edit', onclick: () => openDrawer({ mode: 'edit', cid: c.id }) }),
        h('a', { class: 'btn ghost sm sq dlb', title: 'Download', html: ICON.download }))));
}

function syncCard(el, c) {
  const busy = BUSY(c), bad = c.status === 'error';
  el.classList.toggle('busy', busy); el.classList.toggle('bad', bad);
  $('.ctitle', el).textContent = c.title;
  $('.cmeta', el).textContent = `${fmtTime(c.start)} → ${fmtTime(c.end)} · ${Math.round(c.end - c.start)}s`;
  $('.fmt-tag', el).textContent = (S.cfg.formats.find(f => f.id === c.format) || {}).name || c.format;
  $('.ovt', el).textContent = bad ? (c.error === 'Cancelled' ? 'Cancelled' : 'Render failed') : c.status === 'queued' ? 'In the queue' : 'Working';
  $('.ovm', el).textContent = bad ? (c.error === 'Cancelled' ? 'Press retry to render it again.' : (c.error || '').slice(0, 160)) : c.message || '';
  $('.bar', el).style.display = bad ? 'none' : '';
  $('.bar i', el).style.width = Math.round((c.progress || 0) * 100) + '%';
  $('.rr', el).style.display = bad ? '' : 'none';
  const cc = $('.cc', el);
  cc.style.display = busy ? '' : 'none';
  const cancelling = /Cancelling/.test(c.message || '');
  cc.disabled = cancelling; cc.textContent = cancelling ? 'Cancelling…' : 'Cancel';
  $('.stale', el).style.display = c.stale && c.version && !busy ? 'block' : 'none';
  $('.aiskip', el).style.display = c.ai_upscale && c.ai_error && c.version && !busy ? 'block' : 'none';
  const seen = $('.seen', el), k = c.check;
  seen.style.display = k && !k.ok && !busy ? 'block' : 'none';
  if (k && !k.ok) seen.textContent = (k.fixed ? 'Claude corrected this clip: ' : 'Claude noticed: ') + k.note;
  const v = $('video', el);
  if (c.version && v.dataset.v !== String(c.version)) {
    v.dataset.v = c.version;
    v.poster = `/media/${S.jobId}/clips/${c.id}.jpg?v=${c.version}`;
    v.src = `/media/${S.jobId}/clips/${c.id}.mp4?v=${c.version}`;
  }
  const dl = $('.dlb', el);
  dl.href = c.version ? `/api/jobs/${S.jobId}/clips/${c.id}/download` : '#';
}

async function cancelClip(cid) {
  try { await api(`/api/jobs/${S.jobId}/clips/${cid}/cancel`, { method: 'POST' }); refreshNow(); }
  catch (e) { toast(e.message, true); }
}
async function rerender(cid) {
  try { await api(`/api/jobs/${S.jobId}/clips/${cid}`, { method: 'PATCH', json: {} }); refreshNow(); }
  catch (e) { toast(e.message, true); }
}

async function cancelJob(id, question) {
  if (!confirm(question)) return;
  try { await api(`/api/jobs/${id}/cancel`, { method: 'POST' }); toast('Cancelling…'); refreshNow(); }
  catch (e) { toast(e.message, true); }
}

/* ---------------------------------------------------------------- polling */
function needsPoll() {
  const j = S.job;
  return j && (j.status === 'queued' || j.status === 'running' || j.status === 'review' || j.clips.some(c => BUSY(c) || WRITING(c)));
}
function schedulePoll() {
  clearInterval(S.timer);
  if (!needsPoll()) return;
  S.timer = setInterval(async () => {
    if (!S.jobId) return clearInterval(S.timer);
    try {
      S.job = await api('/api/jobs/' + S.jobId);
      S.resTick = (S.resTick || 0) + 1;
      if (S.resTick % 3 === 1 && S.job.status === 'running') { try { S.res = await api('/api/resources'); } catch { /* optional */ } }
      renderProject(false);
      if (!needsPoll()) { clearInterval(S.timer); refreshJobs(); }
    } catch { /* transient */ }
  }, 1000);
}
async function refreshNow() {
  try { S.job = await api('/api/jobs/' + S.jobId); renderProject(false); schedulePoll(); refreshJobs(); } catch (e) { toast(e.message, true); }
}

/* ---------------------------------------------------------------- framing: where the portrait window sits */
/* Is the whole picture shown at this moment (a point that says so, until the next point)? */
function wholeAt(keys, t) {
  let on = false;
  for (const k of [...keys].sort((a, b) => a.t - b.t)) { if (k.t > t + 0.001) break; on = !!k.w; }
  return on;
}
/* Same maths as window_center() in app/tracking.py, so what the editor shows is what gets rendered. */
function windowCenter(keys, t, cw) {
  const all = keys.map(k => ({ t: +k.t, x: +k.x, g: Math.max(0, +k.g || 0), w: k.w })).sort((a, b) => a.t - b.t);
  for (let i = 0; i < all.length - 1; i++) all[i].g = Math.min(all[i].g, Math.max(0, all[i + 1].t - all[i].t));
  all.forEach((k, i) => { if (i && all[i - 1].w && !k.w) k.g = 0; });          // it waits behind the whole picture, already in place
  const ks = all.filter(k => !k.w);
  if (!ks.length) return 0.5;
  const half = Math.min(0.5, cw / 2), clamp = x => Math.min(Math.max(x, half), 1 - half);
  const pos = ks.map(k => clamp(k.x));
  let v = pos[0];
  for (let i = 1; i < ks.length; i++) {
    const g = ks[i].g;
    let r = g > 0.04 ? Math.min(1, Math.max(0, (t - ks[i].t) / g)) : (t >= ks[i].t ? 1 : 0);
    if (g > 0.04) r = r * r * (3 - 2 * r);
    v += (pos[i] - pos[i - 1]) * r;
  }
  return v;
}

function framingEditor(d, clip, j, st, onChange) {
  const src = j.source;
  const aspect = src.width / src.height;
  const wide = src.width * 16 > src.height * 9 * 1.0001;                 // a portrait source has nothing to slide
  const cwFrac = () => { const [w, tall] = S.cfg.shapes[st.format] || [9, 16]; return Math.min(1, (src.height * w / tall) / src.width); };
  const canCrop = () => wide && S.cfg.cropping.includes(st.format);
  const startMode = clip.crop ? clip.crop.mode : (j.options.follow !== false ? 'auto' : 'center');
  const saved = (clip.crop && clip.crop.keys) || [];
  const fr = {
    mode: startMode, keys: JSON.parse(JSON.stringify(saved)), engine: (clip.crop && clip.crop.engine) || null,
    dirty: false, samples: null, cuts: [], t: 0, busy: false, analysed: saved.length > 0, error: (clip.crop && clip.crop.error) || null,
    autoKeys: startMode === 'auto' ? JSON.parse(JSON.stringify(saved)) : [], info: null,
  };
  const trackers = S.cfg.trackers || {};
  const engines = Object.keys(trackers).filter(e => !trackers[e]);
  let engineSel = 'auto';
  const NAMES = { yunet: 'YuNet', mediapipe: 'MediaPipe' };

  const img = h('img', { class: 'frm-img', alt: '', draggable: 'false' });
  const dimL = h('div', { class: 'frm-dim' }), dimR = h('div', { class: 'frm-dim' });
  const win = h('div', { class: 'frm-win' });
  const faces = h('div', { class: 'frm-faces' });
  const view = h('div', { class: 'frm-view', style: { aspectRatio: String(aspect) } }, img, dimL, dimR, faces, win);
  const scrub = h('input', { type: 'range', class: 'frm-range', min: 0, max: 1, step: 0.1, value: 0, 'aria-label': 'Moment in the clip',
    oninput: () => { fr.t = +scrub.value; paintWin(); paintPoint(); loadFrame(); } });
  const marks = h('div', { class: 'frm-marks' });
  const timeLbl = h('span', { class: 'frm-time' });
  const note = h('div', { class: 'hint' });
  const pointRow = h('div', { class: 'frm-point' });
  const modeSeg = h('div', { class: 'seg' });
  const engSel = h('select', { class: 'frm-eng', 'aria-label': 'Face detector', onchange: () => { engineSel = engSel.value; } },
    h('option', { value: 'auto' }, 'Detector: automatic'),
    ...engines.map(e => h('option', { value: e }, 'Detector: ' + NAMES[e])));
  const findBtn = h('button', { class: 'btn ghost sm', onclick: () => analyse() }, 'Find the speaker');
  const off = h('div', { class: 'hint frm-off' });
  const body = h('div', { class: 'frm-body' },
    modeSeg, view,
    h('div', { class: 'frm-track' }, marks, scrub),
    h('div', { class: 'frm-bar' }, timeLbl, pointRow),
    h('div', { class: 'row frm-find' }, engines.length > 1 ? engSel : null, engines.length ? findBtn : null), note);
  const node = h('div', {}, h('div', { class: 'lab' }, 'Framing'), off, body);

  const len = () => Math.max(0.1, st.end - st.start);
  const absT = () => st.start + fr.t;
  const sorted = () => fr.keys.sort((a, b) => a.t - b.t);
  const near = () => fr.keys.find(k => Math.abs(k.t - absT()) < 0.2);
  const whole = () => fr.mode === 'whole' || (fr.mode !== 'center' && wholeAt(fr.keys, fr.mode === 'manual' && near() ? Math.max(near().t, absT()) : absT()));
  const mark = () => { fr.dirty = true; onChange && onChange(); };

  function currentCenter() {
    return fr.mode === 'center' || !fr.keys.length ? 0.5 : windowCenter(fr.keys, absT(), cwFrac());
  }
  function paintWin() {
    const all = whole(), cw = all ? 1 : cwFrac(), c = all ? 0.5 : currentCenter();
    win.classList.toggle('all', all);
    const left = Math.min(Math.max(c - cw / 2, 0), 1 - cw);
    win.style.left = (left * 100) + '%'; win.style.width = (cw * 100) + '%';
    dimL.style.left = '0'; dimL.style.width = (left * 100) + '%';
    dimR.style.left = ((left + cw) * 100) + '%'; dimR.style.width = ((1 - left - cw) * 100) + '%';
    faces.replaceChildren();
    if (fr.samples && fr.samples.length) {
      let best = fr.samples[0];
      for (const s of fr.samples) if (Math.abs(s[0] - absT()) < Math.abs(best[0] - absT())) best = s;
      if (Math.abs(best[0] - absT()) < 0.5) {
        for (const f of best[2]) faces.append(h('div', { class: 'frm-face' + (f[6] ? ' pick' : ''),
          style: { left: (f[0] * 100) + '%', top: (f[1] * 100) + '%', width: (f[2] * 100) + '%', height: (f[3] * 100) + '%' } }));
      }
    }
    timeLbl.textContent = fmtTime(absT()) + ' · ' + fmtDur(fr.t) + ' into the clip';
  }
  let frameTimer = null;
  function loadFrame() {
    clearTimeout(frameTimer);
    if (!canCrop()) return;
    frameTimer = setTimeout(() => { img.src = `/api/jobs/${j.id}/frame.jpg?t=${absT().toFixed(1)}&w=960`; }, 110);
  }
  function paintMarks() {
    marks.replaceChildren();
    const pos = t => ((t - st.start) / len() * 100) + '%';
    if (fr.mode !== 'center') sorted().forEach((k, i) => {                 // bars where the whole picture is shown
      if (!k.w) return;
      const a = Math.max(st.start, k.t), b = Math.min(st.end, i + 1 < fr.keys.length ? fr.keys[i + 1].t : st.end);
      if (b > a) marks.append(h('i', { class: 'frm-whole', title: 'Whole picture', style: { left: pos(a), width: ((b - a) / len() * 100) + '%' } }));
    });
    for (const c of fr.cuts) if (c > st.start && c < st.end) marks.append(h('i', { class: 'frm-mark cut', title: 'Camera cut', style: { left: pos(c) } }));
    for (const k of fr.keys) if (k.t >= st.start && k.t <= st.end) marks.append(h('i', { class: 'frm-mark key', title: 'Framing point', style: { left: pos(k.t) },
      onclick: () => { fr.t = Math.max(0, Math.min(len(), k.t - st.start)); scrub.value = fr.t; paintWin(); paintPoint(); loadFrame(); } }));
  }
  function paintPoint() {
    pointRow.replaceChildren();
    if (fr.mode !== 'manual' || !canCrop()) return;
    const k = near();
    const set = (g, w) => { k.g = g; if (w) k.w = 1; else delete k.w; mark(); paintWin(); paintMarks(); paintPoint(); paintNote(); };
    if (k) {
      pointRow.append(
        h('button', { class: 'chip' + (!k.w && k.g > 0.04 ? ' on' : ''), title: 'Glide to this position', onclick: () => set(0.6) }, 'Smooth'),
        h('button', { class: 'chip' + (!k.w && k.g <= 0.04 ? ' on' : ''), title: 'Jump to this position at once', onclick: () => set(0) }, 'Jump'),
        h('button', { class: 'chip' + (k.w ? ' on' : ''), title: 'Show the whole picture from here until the next point', onclick: () => set(0, true) }, 'Whole picture'),
        h('button', { class: 'chip', onclick: () => { fr.keys = fr.keys.filter(x => x !== k); if (!fr.keys.length) { fr.mode = 'center'; paintMode(); } mark(); paintAll(); } }, 'Remove point'));
    } else pointRow.append(h('span', { class: 'hint', style: { margin: 0 } }, 'Drag the window to add a point here, or'),
      h('button', { class: 'chip', title: 'Show the whole picture from here until the next point', onclick: addWhole }, 'Whole picture from here'));
  }
  function paintNote() {
    const eng = fr.engine ? NAMES[fr.engine] || fr.engine : null;
    let txt;
    if (!engines.length) txt = 'Following the speaker needs a face detector, and none is installed. You can still place the window by hand.';
    else if (fr.busy) txt = 'Looking at the video for faces and who is speaking. This takes a few seconds.';
    else if (fr.mode === 'whole') txt = 'The whole picture is shown on a blurred background for the whole clip.';
    else if (fr.mode === 'center') txt = 'The middle of the picture is used for the whole clip.';
    else if (fr.mode === 'manual') txt = `Your own framing, ${fr.keys.length} point${fr.keys.length === 1 ? '' : 's'}. Drag the window over the picture at any moment to add or move a point.`;
    else if (fr.error) txt = 'The speaker could not be found (' + fr.error + '). The middle of the picture is used.';
    else if (!fr.analysed) txt = 'The speaker is found automatically when the clip is rendered. Press “Find the speaker” to see it now.';
    else {
      const moves = Math.max(0, fr.keys.length - 1), cuts = fr.cuts.length, slides = fr.keys.filter(k => k.w).length;
      txt = `Found by ${eng || 'the face detector'}: ${moves} move${moves === 1 ? '' : 's'}` + (fr.info ? `, ${cuts} camera cut${cuts === 1 ? '' : 's'}, ${fr.info.seconds} s` : '') +
        (slides ? `. In ${slides} part${slides === 1 ? '' : 's'} nobody is in the picture, so all of it is shown (the bar${slides === 1 ? "" : "s"} above the slider)` : '') +
        '. Amber boxes show the face being followed. Drag the window to take over by hand.';
    }
    note.textContent = txt;
  }
  function paintMode() {
    const mk = (id, label, sub) => h('button', { class: fr.mode === id ? 'on' : '', disabled: fr.busy || (id === 'auto' && !engines.length), onclick: () => pick(id) }, label, h('i', {}, sub));
    modeSeg.replaceChildren(mk('auto', 'Follow the speaker', 'Automatic'), mk('center', 'Centre', 'Fixed'), mk('whole', 'Whole picture', 'For slides'), mk('manual', 'Custom', 'Your points'));
  }
  function paintAll() {
    const ok = canCrop();
    off.style.display = ok ? 'none' : 'block'; body.style.display = ok ? '' : 'none';
    if (!ok) off.textContent = !wide ? 'This video is already tall, so there is nothing to move.'
      : 'This design shows the whole picture, so framing does not apply. Pick one that cuts the picture, such as Creator Pop or Full Bleed, to frame the speaker.';
    scrub.max = len(); if (fr.t > len()) fr.t = 0; scrub.value = fr.t;
    findBtn.disabled = fr.busy; findBtn.textContent = fr.busy ? 'Looking…' : (fr.analysed ? 'Find the speaker again' : 'Find the speaker');
    paintMode(); paintWin(); paintMarks(); paintPoint(); paintNote();
  }

  function setPoint(cx) {
    const cw = cwFrac(), x = Math.min(Math.max(cx, cw / 2), 1 - cw / 2);
    if (fr.mode !== 'manual') {
      if (fr.mode === 'auto' && fr.keys.length) fr.autoKeys = JSON.parse(JSON.stringify(fr.keys));
      if (fr.mode === 'center' || fr.mode === 'whole') fr.keys = [];
      fr.mode = 'manual'; paintMode();
    }
    let k = near();
    if (k) { k.x = +x.toFixed(4); delete k.w; }
    else { k = { t: +absT().toFixed(2), x: +x.toFixed(4), g: fr.t < 0.05 || !fr.keys.length ? 0 : 0.6 }; fr.keys.push(k); sorted(); }
    mark(); paintMarks(); paintWin(); paintPoint(); paintNote();
  }
  function addWhole() {                                       // custom points: the whole picture from this moment on
    let t = absT();
    const cut = fr.cuts.find(c => Math.abs(c - t) < 0.25);    // a camera cut right here: change exactly with it
    if (cut) t = cut;
    fr.keys.push({ t: +t.toFixed(3), x: +currentCenter().toFixed(4), g: 0, w: 1 }); sorted();
    mark(); paintMarks(); paintWin(); paintPoint(); paintNote();
  }
  let dragging = false;
  const move = e => { const r = view.getBoundingClientRect(); setPoint((e.clientX - r.left) / r.width); };
  view.addEventListener('pointerdown', e => { if (!canCrop()) return; dragging = true; view.setPointerCapture(e.pointerId); move(e); });
  view.addEventListener('pointermove', e => { if (dragging) move(e); });
  view.addEventListener('pointerup', () => { dragging = false; });
  view.addEventListener('pointercancel', () => { dragging = false; });

  async function analyse() {
    if (fr.busy) return;
    fr.busy = true; paintAll();
    try {
      const r = await api(`/api/jobs/${j.id}/clips/${d.cid}/crop/analyse`, { json: { engine: engineSel === 'auto' ? null : engineSel, start: st.start, end: st.end } });
      fr.keys = r.keys; fr.autoKeys = JSON.parse(JSON.stringify(r.keys)); fr.engine = r.engine; fr.samples = r.samples; fr.cuts = r.cuts;
      fr.mode = 'auto'; fr.analysed = true; fr.error = null; fr.info = r; mark();
    } catch (e) { toast(e.message, true); }
    fr.busy = false; paintAll(); loadFrame();
  }
  function pick(id) {
    if (fr.busy || fr.mode === id) return;
    if (fr.mode === 'manual') fr.manualKeys = JSON.parse(JSON.stringify(fr.keys));        // remember hand-made points
    if (id === 'center' || id === 'whole') { if (fr.mode === 'auto') fr.autoKeys = JSON.parse(JSON.stringify(fr.keys)); fr.mode = id; fr.keys = []; mark(); }
    else if (id === 'manual') {
      if (fr.mode === 'auto') fr.autoKeys = JSON.parse(JSON.stringify(fr.keys));
      fr.mode = 'manual';
      if (fr.manualKeys && fr.manualKeys.length) fr.keys = JSON.parse(JSON.stringify(fr.manualKeys));
      else if (!fr.keys.length) fr.keys = [{ t: +st.start.toFixed(2), x: 0.5, g: 0 }];     // otherwise start from what was found
      mark();
    } else {
      if (fr.autoKeys.length) { fr.mode = 'auto'; fr.keys = JSON.parse(JSON.stringify(fr.autoKeys)); mark(); }
      else { fr.mode = 'auto'; fr.keys = []; analyse(); return; }
    }
    paintAll();
  }

  return {
    node,
    get dirty() { return fr.dirty; },
    update() { paintAll(); loadFrame(); },
    payload() { return { mode: fr.mode, keys: fr.mode === 'center' || fr.mode === 'whole' ? [] : fr.keys, engine: fr.engine }; },
  };
}

/* ---------------------------------------------------------------- drawer */
function closeDrawer() {
  if ($('#drawer').contains(document.activeElement)) document.activeElement.blur();          // saves a post text that is being typed
  if (S.drawer && S.drawer.stop) S.drawer.stop();
  S.drawer = null;
  $('#drawer').classList.remove('on'); $('#scrim').classList.remove('on');
  $('#drawer').setAttribute('aria-hidden', 'true');
}
$('#scrim').addEventListener('click', () => { closeDrawer(); closeModal(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') { closeDrawer(); closeModal(); } });

function openDrawer(d) {
  S.drawer = d;
  const j = S.job;
  const clip = d.mode === 'edit' ? j.clips.find(c => c.id === d.cid) : null;
  const dur = j.source.duration;
  const titleWas = clip ? (clip.show_title == null ? j.options.show_title !== false : !!clip.show_title) : true;
  const capsWas = clip ? (clip.captions == null ? j.options.captions !== false : !!clip.captions) : true;
  const trailWas = clip ? (clip.outro == null ? !!j.options.outro : !!clip.outro) : false;
  const st = { start: clip ? clip.start : 0, end: clip ? clip.end : Math.min(dur, 45), format: clip ? clip.format : j.options.format, version: clip ? clip.version : 0, show_title: titleWas, captions: capsWas, outro: trailWas };
  d.state = st;
  let fr = null;                       // the framing editor (edit mode only)

  const titleInp = h('input', { class: 'inp', value: clip ? clip.title : '', placeholder: d.mode === 'new' ? 'Optional. Leave empty to auto-name' : '', maxlength: 120, oninput: () => { if (d.ready) schedulePreviews(); } });
  const mkTime = key => {
    const inp = h('input', { class: 'inp', value: fmtTime(st[key]), onchange: () => {
      const v = parseTime(inp.value); if (!isNaN(v)) st[key] = Math.min(dur, Math.max(0, v)); paint();
    } });
    const nudge = dlt => h('button', { class: 'chip', onclick: () => { st[key] = Math.min(dur, Math.max(0, +(st[key] + dlt).toFixed(2))); paint(); } }, (dlt > 0 ? '+' : '') + dlt + 's');
    return { inp, node: h('div', {}, inp, h('div', { class: 'nudges' }, [-5, -1, 1, 5].map(nudge)), h('small', {}, key === 'start' ? 'Trim the start' : 'Trim the end')) };
  };
  const ts = mkTime('start'), te = mkTime('end');
  const durEl = h('div', { class: 'durline' });
  function paint() {
    ts.inp.value = fmtTime(st.start); te.inp.value = fmtTime(st.end);
    const len = st.end - st.start;
    durEl.replaceChildren(h('span', {}, 'Clip length'), h('b', { style: { color: len < 3 || len > 600 ? 'var(--bad)' : '' } }, fmtDur(len)));
    if (d.ready) { schedulePreviews(); if (fr) fr.update(); }
  }
  paint();

  /* per-clip title switch */
  const titleBtn = h('button', { class: 'chip', onclick: () => { st.show_title = !st.show_title; paintTitleSwitch(); schedulePreviews(); } });
  const titleNote = h('small');
  const titleSwitch = h('div', { class: 'titleswitch' }, h('div', {}, h('b', { style: { fontWeight: 540, fontSize: '13px' } }, 'Show the title on this clip'), titleNote), titleBtn);
  function paintTitleSwitch() {
    const none = !formatOf(st.format).title, opens = formatOf(st.format).opens_with_title;
    titleBtn.classList.toggle('on', st.show_title && !none);
    titleBtn.disabled = none;
    titleBtn.textContent = none ? 'No title' : st.show_title ? 'Title on' : 'Title off';
    titleNote.textContent = none ? `${formatOf(st.format).name} never shows a title.` : st.show_title ? (opens ? 'The title fills the screen at the start of the clip.' : 'The title appears at the top of the clip.')
      : opens ? 'Without the title, this design shows only the video and the captions.' : 'The clip is made without a title.';
  }

  /* per-clip captions switch */
  const capsBtn = h('button', { class: 'chip', onclick: () => { st.captions = !st.captions; paintCapsSwitch(); schedulePreviews(); } });
  const capsNote = h('small');
  const capsSwitch = h('div', { class: 'titleswitch' }, h('div', {}, h('b', { style: { fontWeight: 540, fontSize: '13px' } }, 'Show captions on this clip'), capsNote), capsBtn);
  function paintCapsSwitch() {
    capsBtn.classList.toggle('on', st.captions);
    capsBtn.textContent = st.captions ? 'Captions on' : 'Captions off';
    capsNote.textContent = st.captions ? 'Words appear on screen as they are spoken.' : 'The clip is made without captions.';
  }

  /* per-clip trailing video switch */
  const trailBtn = h('button', { class: 'chip', onclick: () => { st.outro = !st.outro; paintTrailSwitch(); } });
  const trailNote = h('small');
  const trailSwitch = h('div', { class: 'titleswitch' }, h('div', {}, h('b', { style: { fontWeight: 540, fontSize: '13px' } }, 'Add the trailing video to this clip'), trailNote), trailBtn);
  function paintTrailSwitch() {
    const t = S.cfg.trailing;
    trailBtn.classList.toggle('on', st.outro && t.available);
    trailBtn.disabled = !t.available;
    trailBtn.textContent = st.outro && t.available ? 'Trailing video on' : 'Trailing video off';
    trailNote.replaceChildren(...(!t.available ? ['Upload one in ', h('a', { onclick: openSettings }, 'Settings'), ' first.']
      : [st.outro ? `Your trailing video plays after the clip and makes it ${t.seconds} seconds longer.` : 'The clip ends where it ends, with nothing added.']));
  }

  /* optional AI upscale for this clip */
  const aiWas = !!(clip && clip.ai_upscale);
  let aiOn = aiWas, aiPlan = null;
  const aiBtn = h('button', { class: 'chip', onclick: () => { if (aiBtn.disabled) return; aiOn = !aiOn; paintAi(); } });
  const aiNote = h('small');
  const aiBox = h('div', {}, h('div', { class: 'lab' }, 'AI upscale (optional)'),
    h('div', { class: 'titleswitch' }, h('div', {}, h('b', { style: { fontWeight: 540, fontSize: '13px' } }, 'Clean up and enlarge the picture with AI'), aiNote), aiBtn));
  function paintAi() {
    const p = aiPlan;
    aiBtn.classList.toggle('on', aiOn);
    aiBtn.textContent = aiOn ? 'AI upscale on' : 'AI upscale off';
    if (!p) { aiNote.textContent = 'Checking…'; aiBtn.disabled = true; return; }
    const unusable = !p.installed || ((!p.useful || !p.memory_ok) && !aiOn);      // what is on can always be switched off
    aiBtn.disabled = unusable;
    const len = Math.max(3, st.end - st.start), base = clip ? Math.max(1, clip.end - clip.start) : len;
    const secs = p.seconds != null ? p.seconds * len / base : null;
    let t;
    if (!p.installed) { aiNote.replaceChildren('Not installed. A small optional download (about ' + (S.ai ? S.ai.download.mb : 5) + ' MB) from ', h('a', { onclick: openSettings }, 'Settings'), '.'); return; }
    if (!p.useful) t = p.reason || 'Not useful for this design.';
    else if (!p.memory_ok) t = `Needs ${p.ram_need_gb} GB of free memory and this computer has ${p.ram_free_gb.toFixed(1)} GB free right now. ` +
      (aiOn ? 'If it is still short when the clip is made, the normal picture is used.' : 'Close some programs; this switches back on by itself.');
    else if (secs == null) { aiNote.replaceChildren('Run the speed test in ', h('a', { onclick: openSettings }, 'Settings'), ' to see how long this would take.'); return; }
    else {
      t = `Adds ${fmtLeft(secs)} to this clip` + (p.cached ? ' (already made for this clip, so re-renders are quick)' : '') + '. The picture gets cleaner edges, not new detail; it helps most on low-quality sources.';
      if (p.too_slow) t += ' Very slow on this computer.';
    }
    if (aiOn && clip && clip.ai_error) t += ' Last time it could not run: ' + clip.ai_error;
    aiNote.textContent = t;
  }
  let aiTimer = null;
  const loadAiPlan = async () => {
    if (!clip) return;
    clearTimeout(aiTimer);
    const fmt = st.format;
    let plan = null;
    try { if (!S.ai) S.ai = await api('/api/upscale'); plan = await api(`/api/jobs/${j.id}/clips/${d.cid}/upscale?fmt=${fmt}`); } catch { /* shown as "Checking" */ }
    if (S.drawer !== d) return;                                    // the editor was closed meanwhile
    if (fmt === st.format) { aiPlan = plan; paintAi(); }
    clearTimeout(aiTimer);
    aiTimer = setTimeout(loadAiPlan, 3000);                        // free memory changes all the time: keep the switch honest
  };

  /* design picker: in edit mode each card shows a real frame of THIS clip rendered in that design */
  const real = d.mode === 'edit';
  if (real) fr = framingEditor(d, clip, j, st, () => { /* a framing change is saved with Apply */ });
  const fmts = h('div', { class: 'mini-fmts' });
  let painted = false;
  const groups = designGroups(st.format, list => { fmts.replaceChildren(...list.map(f => {
    const box = h('div', { class: 'pvbox' }, h('div', { class: 'pvfallback', html: designPicture(f.id) }));
    return h('button', { class: st.format === f.id ? 'on' : '', 'data-id': f.id, onclick: () => {
      st.format = f.id; $$('.mini-fmts button', fmts).forEach(b => b.classList.toggle('on', b.dataset.id === f.id));
      if (real) { paintTitleSwitch(); if (fr) fr.update(); loadAiPlan(); }
    } }, box, h('span', {}, f.name), groups.star(f.id));
  })); if (painted) loadPreviews(); });                // only the designs of the open group are drawn
  let pvTimer = null;
  const pics = new Map(), asked = new Set();           // the pictures that are here, and the ones on their way
  let wanted = [];                                      // still to ask for: only the open group, so it never waits for another one
  const putPic = url => $$('.mini-fmts button', fmts).forEach(btn => {
    if (btn.dataset.pv !== url) return;
    const box = $('.pvbox', btn), img = pics.get(url);
    box.classList.remove('loading');
    if (img) { $$('.pvimg', box).forEach(x => x.remove()); box.append(img); box.classList.add('real'); }
  });
  const askPics = () => {
    while (asked.size < 3 && wanted.length) {
      const url = wanted.shift(), img = new Image();
      const done = good => { asked.delete(url); if (good) pics.set(url, img); putPic(url); askPics(); };
      asked.add(url);
      img.className = 'pvimg';
      img.onload = () => done(true);
      img.onerror = () => done(false);
      img.src = url;
    }
  };
  const loadPreviews = () => {
    if (!real) return;
    const len = st.end - st.start;
    if (!(len >= 3 && len <= 600)) return;
    const now = S.job.clips.find(c => c.id === d.cid) || clip;           // a new version can have other words or framing
    const q = new URLSearchParams({ v: now.version || 0, start: st.start, end: st.end, title: titleInp.value.trim() || (clip ? clip.title : ''), show_title: st.show_title, captions: st.captions });
    wanted = [];
    $$('.mini-fmts button', fmts).forEach(btn => {
      const id = btn.dataset.id;
      const url = btn.dataset.pv = `/api/jobs/${j.id}/clips/${d.cid}/preview/${id}.jpg?${q}` + (id === 'signature' ? '&logo=' + S.cfg.logo.v : '');
      if (pics.has(url)) return putPic(url);
      $('.pvbox', btn).classList.add('loading');
      if (!asked.has(url)) wanted.push(url);
    });
    askPics();
  };
  const schedulePreviews = () => { clearTimeout(pvTimer); pvTimer = setTimeout(loadPreviews, 800); };
  d.stop = () => { clearTimeout(pvTimer); clearTimeout(aiTimer); wanted = []; };
  d.reloadPreviews = loadPreviews;

  const body = h('div', { class: 'db' });
  const banner = h('div', { id: 'dbanner' });
  body.append(banner);
  body.append(h('div', {}, h('div', { class: 'lab' }, 'Title', d.mode === 'edit' ? h('a', { onclick: async () => {
    try { await api(`/api/jobs/${j.id}/clips/${d.cid}/retitle`, { method: 'POST' }); toast('Writing a new title…'); refreshNow(); } catch (e) { toast(e.message, true); }
  } }, 'Write a new one with AI') : null), titleInp,
    d.mode === 'edit' ? titleSwitch : null));
  if (d.mode === 'edit') {
    const wm = h('select', {}, S.cfg.whisper_models.map(m => h('option', { value: m.id, selected: m.id === 'medium' }, `${m.label} · ${m.hint}`)));
    body.append(h('div', {}, h('div', { class: 'lab' }, 'Captions'), capsSwitch,
      h('div', { class: 'row' }, wm, h('button', { class: 'btn ghost', id: 'resub', style: { flex: 'none' }, onclick: async () => {
        try { await api(`/api/jobs/${j.id}/clips/${d.cid}/resubtitle`, { json: { model: wm.value, language: j.options.language } }); toast('Re-subtitling this clip…'); refreshNow(); }
        catch (e) { toast(e.message, true); }
      } }, 'Re-subtitle')),
      h('div', { class: 'hint' }, 'Transcribes just this clip again with a more accurate model, then re-renders it.')));
  }
  body.append(h('div', {}, h('div', { class: 'lab' }, d.mode === 'edit' ? 'Trim' : 'Time range'), h('div', { class: 'trim' }, ts.node, te.node), durEl,
    h('div', { class: 'hint', style: { marginTop: '8px' } }, 'Type seconds or m:ss. The source video is ' + fmtTime(dur) + ' long.')));
  groups.paint(); painted = true;
  body.append(h('div', {}, h('div', { class: 'lab' }, 'Design'), groups.bar, fmts));
  if (fr) body.append(fr.node);

  if (d.mode === 'edit') {
    body.append(h('div', {}, h('div', { class: 'lab' }, 'Trailing video'), trailSwitch));
    body.append(postBox(j, clip));
    body.append(aiBox);
    body.append(h('div', {}, h('div', { class: 'lab' }, 'Download'), h('div', { class: 'dl' },
      h('a', { class: 'btn ghost', href: `/api/jobs/${j.id}/clips/${d.cid}/download`, html: ICON.download + ' Finished clip' }),
      h('a', { class: 'btn ghost', href: `/api/jobs/${j.id}/clips/${d.cid}/download?raw=true`, html: ICON.download + ' Raw cut' }),
      h('button', { class: 'btn ghost', id: 'srtbtn', title: 'A subtitle file (SRT) for YouTube and video editors', html: ICON.download + ' Subtitles', onclick: async () => {
        try { const f = await api(`/api/jobs/${j.id}/clips/${d.cid}/subtitles`); saveText(f.name, f.text); } catch (e) { toast(e.message, true); }
      } }))));
    body.append(h('div', {}, h('button', { class: 'btn ghost danger sm', html: ICON.trash + ' Delete this clip', onclick: async () => {
      if (!confirm('Delete this clip?')) return;
      try { await api(`/api/jobs/${j.id}/clips/${d.cid}`, { method: 'DELETE' }); closeDrawer(); refreshNow(); } catch (e) { toast(e.message, true); }
    } })));
  }

  const apply = h('button', { class: 'btn primary', id: 'applybtn', onclick: async () => {
    try {
      if (d.mode === 'new') {
        await api(`/api/jobs/${j.id}/clips`, { json: { start: st.start, end: st.end, title: titleInp.value.trim() || null } });
        toast('Clip added. Rendering…');
      } else {
        await api(`/api/jobs/${j.id}/clips/${d.cid}`, { method: 'PATCH', json: { start: st.start, end: st.end, title: titleInp.value.trim() || undefined, format: st.format,
          ...(st.show_title !== titleWas ? { show_title: st.show_title } : {}),
          ...(st.captions !== capsWas ? { captions: st.captions } : {}),
          ...(st.outro !== trailWas ? { outro: st.outro } : {}),
          ...(fr && fr.dirty ? { crop: fr.payload() } : {}),
          ...(aiOn !== aiWas ? { ai_upscale: aiOn } : {}) } });
        toast('Applying changes. Re-rendering…');
      }
      closeDrawer(); refreshNow();
    } catch (e) { toast(e.message, true); }
  } }, d.mode === 'new' ? 'Create clip' : 'Apply & re-render');

  $('#drawer').replaceChildren(
    h('div', { class: 'dh' }, h('h2', {}, d.mode === 'new' ? 'Add a clip' : 'Edit clip'), h('button', { class: 'dx', html: ICON.x, onclick: closeDrawer })),
    body, h('div', { class: 'df' }, h('button', { class: 'btn ghost', onclick: closeDrawer }, 'Cancel'), apply));
  $('#drawer').classList.add('on'); $('#scrim').classList.add('on'); $('#drawer').setAttribute('aria-hidden', 'false');
  d.ready = true;
  if (real) { paintTitleSwitch(); paintCapsSwitch(); paintTrailSwitch(); if (fr) fr.update(); paintAi(); loadAiPlan(); }
  loadPreviews();
  syncDrawer();
}

/* The text to paste next to a clip when it is posted: written on request, then the person's to change. */
function postBox(j, clip) {
  const url = `/api/jobs/${j.id}/clips/${clip.id}/post`;
  const text = h('textarea', { class: 'inp note post', rows: 5, maxlength: 2200, 'aria-label': 'Post text' });
  const write = async () => { try { await api(url, { method: 'POST' }); refreshNow(); } catch (e) { toast(e.message, true); } };
  const again = h('a', { onclick: write }, 'Write a new one');
  const go = h('button', { class: 'btn ghost', onclick: write }, 'Write post text');
  const copy = h('button', { class: 'btn ghost', onclick: async () => {
    try { await navigator.clipboard.writeText(text.value); } catch { text.select(); document.execCommand('copy'); }
    toast('Copied');
  } }, 'Copy');
  const wait = h('span', { class: 'grow' });
  const busy = h('div', { class: 'banner', style: { margin: 0 } }, h('div', { class: 'spin', style: { width: '16px', height: '16px', borderWidth: '2px' } }), wait);
  const problem = h('div', { class: 'err' });
  const hint = h('div', { class: 'hint' }, 'A caption and hashtags to paste next to the video when you post it. It is not shown in the video.');
  let saved = '';
  text.addEventListener('change', async () => {
    if (text.value === saved) return;
    try { await api(url, { method: 'PUT', json: { text: text.value } }); saved = text.value; clip.post = { status: 'ready', text: saved }; toast('Post text saved'); }
    catch (e) { toast(e.message, true); }
  });
  const box = h('div', { id: 'postbox' }, h('div', { class: 'lab' }, 'Post text', again), busy, text, h('div', { class: 'row' }, go, copy), problem, hint);
  const show = (el, on) => { el.style.display = on ? '' : 'none'; };
  box.paint = c => {
    const p = c.post || {}, writing = p.status === 'writing', has = !!p.text;
    wait.textContent = !S.claude.connected ? `Claude is not connected. ${CLAUDE_BACK}` : 'Claude is writing the post text…';
    show(busy, writing); show(text, has && !writing); show(again, has && !writing); show(copy, has && !writing); show(go, !has && !writing);
    show(problem, p.status === 'error'); problem.textContent = p.error || '';
    if ((p.text || '') !== saved && document.activeElement !== text) { saved = p.text || ''; text.value = saved; }
  };
  box.paint(clip);
  return box;
}

function saveText(name, text) {
  const a = h('a', { href: URL.createObjectURL(new Blob([text], { type: 'application/x-subrip' })), download: name });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}

function syncDrawer() {
  const d = S.drawer; if (!d || d.mode !== 'edit') return;
  const c = S.job.clips.find(x => x.id === d.cid);
  const banner = $('#dbanner'); if (!banner) return;
  if (!c) { closeDrawer(); return; }
  if (d.version !== undefined && d.version !== c.version) d.reloadPreviews();       // written again while the panel is open
  d.version = c.version;
  const busy = BUSY(c);
  const cancelling = /Cancelling/.test(c.message || '');
  if (busy) {
    banner.replaceChildren(h('div', { class: 'banner' }, h('div', { class: 'spin', style: { width: '16px', height: '16px', borderWidth: '2px' } }),
      h('span', { class: 'grow' }, c.message || (c.status === 'queued' ? 'Waiting in the queue…' : 'Rendering…')),
      h('button', { class: 'btn ghost sm danger', disabled: cancelling, onclick: () => cancelClip(c.id) }, cancelling ? 'Cancelling…' : 'Cancel render')));
  } else if (c.stale && c.version) {
    banner.replaceChildren(h('div', { class: 'banner warn' }, h('span', { class: 'grow' }, 'The last change was not rendered. The video shows the previous version.'),
      h('button', { class: 'btn ghost sm', onclick: () => rerender(c.id) }, 'Render now')));
  } else banner.replaceChildren();
  $('#postbox').paint(c);
  for (const id of ['applybtn', 'resub']) { const b = $('#' + id); if (b) b.disabled = busy; }
}

/* ---------------------------------------------------------------- settings modal */
function closeModal() { $('#modal').classList.remove('on'); }
/* The user's own logo or trailing video. Saved as soon as a file is chosen; the default can be brought back. */
function brandField(o) {
  const own = h('span', { class: 'ok' });
  const file = h('input', { type: 'file', accept: o.accept, 'data-kind': o.key, style: { display: 'none' } });
  const up = h('button', { class: 'btn ghost sm', onclick: () => file.click() });
  const reset = h('button', { class: 'btn ghost sm', onclick: () => change({ method: 'DELETE' }, o.resetDone || `Default ${o.name} restored`) }, o.reset || `Use the default ${o.name}`);
  const note = h('span', { class: 'hint', style: { margin: 0 } });
  const paint = () => {
    const st = S.cfg[o.key];
    o.show(st);
    own.textContent = st.custom ? `Your ${o.name}` : '';
    up.textContent = st.custom ? `Change the ${o.name}` : `Upload a ${o.name}`;
    reset.style.display = st.custom ? '' : 'none';
  };
  const change = async (req, done) => {
    up.disabled = reset.disabled = true;
    note.textContent = req.body ? o.busy : '';
    try { S.cfg[o.key] = await api(o.url, req); paint(); toast(done); }
    catch (e) { toast(e.message, true); }
    finally { up.disabled = reset.disabled = false; note.textContent = ''; file.value = ''; }
  };
  file.onchange = () => {
    if (!file.files[0]) return;
    const fd = new FormData();
    fd.append('file', file.files[0]);
    change({ method: 'POST', body: fd }, o.saved);
  };
  paint();
  return h('div', { class: 'field' }, h('label', {}, o.label, own), h('div', { class: 'brandbox' }, o.view),
    h('div', { class: 'brandbtns' }, up, reset, note, file), h('div', { class: 'hint' }, o.hint));
}

function logoSettingsField() {
  const img = h('img', { alt: 'Logo' });
  const none = h('span', { class: 'hint', style: { margin: 0 } }, 'No logo yet: its place in the Signature design stays empty');
  return brandField({
    key: 'logo', name: 'logo', label: 'Logo', url: '/api/logo', view: h('div', {}, img, none), reset: 'Remove the logo', resetDone: 'Logo removed', busy: 'Saving…', saved: 'Logo saved',
    accept: '.png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp', show: st => {
      img.style.display = st.available ? '' : 'none'; none.style.display = st.available ? 'none' : '';
      if (st.available) img.src = '/api/logo.png?v=' + st.v; else img.removeAttribute('src');
    },
    hint: 'Shown at the top of the Signature design, on this dark background. A light logo saved as a PNG with a see-through background looks best. Clips you already made keep their old logo until you render them again.',
  });
}

function trailingSettingsField() {
  const vid = h('video', { controls: true, preload: 'metadata', playsinline: true });
  const none = h('span', { class: 'hint', style: { margin: 0 } }, 'No trailing video yet');
  const len = h('small');
  return brandField({
    key: 'trailing', name: 'trailing video', label: 'Trailing video', url: '/api/trailing', view: h('div', { class: 'trailview' }, vid, none, len),
    busy: 'Preparing your video…', saved: 'Trailing video saved', accept: '.mp4,.mov,.mkv,.avi,.webm,.m4v,video/*',
    show: st => {
      vid.style.display = st.available ? '' : 'none'; none.style.display = st.available ? 'none' : '';
      len.textContent = st.available ? `${st.seconds} seconds` : '';
      if (st.available) vid.src = '/api/trailing.mp4?v=' + st.v; else vid.removeAttribute('src');
    },
    hint: `Plays after the end of a clip, with its own sound. Up to ${S.cfg.trailing.max_seconds} seconds; a tall 1080 × 1920 video fits best. Saving it here does not switch it on: turn on Trailing video for a project, or in a clip's editor. Clips you already made keep the old one until you render them again.`,
  });
}

function aiSettingsField() {
  const box = h('div', { class: 'field aibox' });
  let timer = null, memTimer = null;
  const paint = st => {
    S.ai = st;
    const kids = [h('label', {}, 'AI upscaling (optional)')];
    const hint = t => h('div', { class: 'hint' }, t);
    kids.push(hint('Cleans up soft or blocky pictures with Upscayl Lite (an AI model that runs on your graphics chip). It makes edges cleaner, it does not add real detail, and it helps most on low-quality sources such as 360p or 480p downloads. On sharp HD video the Better quality setting already looks as good, and AI can take much longer than the video itself. It is switched on per clip, never automatically.'));
    if (st.install.running) {
      kids.push(hint(`${st.install.note}… ${Math.round(st.install.frac * 100)}%`));
      if (!timer) timer = setInterval(() => refresh(), 600);
    } else {
      if (timer) { clearInterval(timer); timer = null; }
      if (st.install.error) kids.push(h('div', { class: 'hint', style: { color: 'var(--bad)' } }, st.install.error));
      if (!st.installed) {
        kids.push(hint(`Download size: ${st.download.mb} MB (${st.download.items.map(i => `${i.name} ${i.mb} MB`).join(', ')}) from ${st.source}. Upscayl is ${st.licence} software. It is saved in ChopScene's own folder and run as a separate program.`));
        kids.push(h('div', { class: 'row' }, h('button', { class: 'btn ghost', onclick: async () => { try { paint(await api('/api/upscale/install', { method: 'POST' })); } catch (e) { toast(e.message, true); } } }, `Download (${st.download.mb} MB)`)));
      } else {
        const b = st.benchmark;
        if (st.test.running) kids.push(hint('Testing the speed on a few frames…'));
        else if (b) {
          const hd = 30 * 0.657 * b.sec_per_mpx, low = 30 * 0.0727 * b.sec_per_mpx;
          kids.push(hint(`Speed test: ${b.sec_per_frame_at_608x1080} s per full-HD frame. A clip would take about ${Math.round(hd)} s of waiting for each second of video when the source is 1080p, and about ${Math.round(low)} s for each second when the source is 360p.`));
        } else kids.push(hint('Installed. Run the speed test so ChopScene can tell how long a clip would take.'));
        if (!st.memory_ok) kids.push(hint(`AI upscaling needs ${st.ram_need_gb} GB of free memory and this computer has ${st.ram_free_gb.toFixed(1)} GB free right now, so it is switched off until there is more.`));
        if (st.test.error) kids.push(h('div', { class: 'hint', style: { color: 'var(--bad)' } }, st.test.error));
        kids.push(h('div', { class: 'row' },
          h('button', { class: 'btn ghost', disabled: st.test.running || !st.memory_ok, onclick: async () => {
            paint({ ...st, test: { running: true, error: null } });
            try { paint(await api('/api/upscale/test', { method: 'POST' })); } catch (e) { toast(e.message, true); refresh(); } } }, b ? 'Run the speed test again' : 'Run the speed test'),
          h('button', { class: 'btn ghost danger', onclick: async () => { if (!confirm('Uninstall the AI upscaler?\n\nThis deletes the upscaler program and its AI model, not just temporary files. AI upscale will stay off until you download it again (about 5 MB).\n\nYour projects and finished clips are not changed.')) return; try { paint(await api('/api/upscale', { method: 'DELETE' })); } catch (e) { toast(e.message, true); } } }, 'Uninstall AI upscaler')));
      }
    }
    box.replaceChildren(...kids);
    clearTimeout(memTimer);
    if (st.installed && !st.install.running && !st.test.running) memTimer = setTimeout(refresh, 3000);     // follow the free memory
  };
  const refresh = async (first) => {
    if (first !== true && (!box.isConnected || !$('#modal').classList.contains('on'))) { clearInterval(timer); timer = null; return; }     // the window was closed
    try { paint(await api('/api/upscale')); } catch { /* keep what is shown */ }
  };
  box.append(h('div', { class: 'hint' }, 'Checking…'));
  refresh(true);
  return box;
}

function openSettings() {
  const cfg = S.cfg;
  const perf = { mode: cfg.resource_mode || 'auto', engine: cfg.engine || 'auto', tracker: cfg.tracker || 'auto' };
  const resNote = h('div', { class: 'hint resnote' }, 'Reading your computer…');
  api('/api/resources').then(r => {
    resNote.textContent = `This computer: ${r.cores} threads (${r.physical_cores} cores), ${r.ram_free_gb} of ${r.ram_total_gb} GB RAM free` + (r.on_battery ? ', on battery' : '') +
      `. Right now ChopScene may run up to ${r.limits.render} render${r.limits.render === 1 ? '' : 's'} and ${r.limits.whisper} transcription part${r.limits.whisper === 1 ? '' : 's'} at once.`;
  }).catch(() => { resNote.textContent = ''; });
  const claude = { ask_first: cfg.ask_first, check_clips: cfg.check_clips };
  const sw = (label, sub, key) => {
    const el = h('div', { class: 'tg' + (claude[key] ? ' on' : ''), onclick: () => { claude[key] = !claude[key]; el.classList.toggle('on', claude[key]); } },
      h('div', {}, h('b', {}, label), h('span', {}, sub)), h('div', { class: 'sw' }));
    return el;
  };
  const modal = h('div', { class: 'modal' },
    h('h2', {}, 'Settings'),
    h('div', { class: 'field' }, h('label', {}, 'Claude'), h('div', { class: 'toggles' },
      sw('Ask me before making clips', 'See the moments Claude picked, change them and approve. Also applies in the chat.', 'ask_first'),
      sw('Check the finished clips', 'Claude looks at every clip and corrects a bad one once. Uses a little more of your Claude plan.', 'check_clips'))),
    logoSettingsField(),
    trailingSettingsField(),
    h('div', { class: 'field' }, h('label', {}, 'Performance'),
      seg([{ id: 'auto', label: 'Auto', hint: 'Recommended' }, { id: 'gentle', label: 'Gentle', hint: 'Keeps the PC quiet' }, { id: 'max', label: 'Maximum', hint: 'Uses everything' }],
        perf.mode, id => { perf.mode = id; }),
      h('div', { class: 'hint' }, 'ChopScene checks your CPU, free memory and battery all the time and only runs as many things at once as your computer can take. Auto adapts by itself.'),
      resNote),
    h('div', { class: 'field' }, h('label', {}, 'Speech recognition engine'),
      seg([{ id: 'auto', label: 'Auto', hint: cfg.faster_available ? 'Fast when possible' : 'Standard only' }, { id: 'faster', label: 'Faster', hint: 'Same model, quicker' }, { id: 'original', label: 'Standard', hint: 'Reference' }],
        perf.engine, id => { perf.engine = id; }),
      h('div', { class: 'hint' }, 'Both run the same Whisper models. The faster engine splits long videos at quiet moments and transcribes the parts side by side, as far as your computer allows.')),
    h('div', { class: 'field' }, h('label', {}, 'Face detector (follows the speaker)'),
      seg([{ id: 'auto', label: 'Auto' }, { id: 'yunet', label: 'YuNet', hint: cfg.trackers.yunet ? 'Not available' : 'Lighter' }, { id: 'mediapipe', label: 'MediaPipe', hint: cfg.trackers.mediapipe ? 'Not available' : 'Most accurate' }],
        perf.tracker, id => { perf.tracker = id; }),
      h('div', { class: 'hint' }, 'Both find faces and watch mouths to see who is talking. MediaPipe was the most accurate on the test videos (YuNet fills in any face it misses); YuNet alone is lighter but picks the wrong speaker more often. Auto prefers MediaPipe.')),
    aiSettingsField(),
    h('div', { class: 'mrow' }, h('button', { class: 'btn ghost', onclick: closeModal }, 'Cancel'), h('button', { class: 'btn primary', onclick: async () => {
      try {
        S.cfg = await api('/api/settings', { json: { ...claude, resource_mode: perf.mode, engine: perf.engine, tracker: perf.tracker } });
        closeModal(); toast('Settings saved');
        if (!S.jobId) renderCreate();
      } catch (e) { toast(e.message, true); }
    } }, 'Save')));
  $('#modal').replaceChildren(modal);
  $('#modal').classList.add('on');
  $('#modal').onclick = e => { if (e.target === $('#modal')) closeModal(); };
}

/* The page is newer than the program behind it: say what to do instead of failing on the first click. */
function showRestart() {
  document.body.replaceChildren(h('div', { class: 'modal-wrap on' }, h('div', { class: 'modal', role: 'alert' },
    h('h2', {}, 'ChopScene was updated'),
    h('p', { style: { marginTop: 0 } }, 'Go to Claude Code and say “restart ChopScene”.'),
    h('div', { class: 'hint', style: { margin: 0 } }, 'This page continues by itself when ChopScene is back. Your projects are safe; a project that was still being made can be resumed.'))));
  setInterval(async () => { try { if ((await api('/api/config')).needs_restart === false) location.reload(); } catch { /* not back yet */ } }, 2500);
}

/* ---------------------------------------------------------------- boot */
(async function boot() {
  S.cfg = await api('/api/config');
  if (S.cfg.needs_restart !== false) return showRestart();      // also when a server from before this check answers
  if (!S.cfg.ffmpeg) toast('ffmpeg was not found. Install it (winget install Gyan.FFmpeg) and restart ChopScene.', true);
  if (!S.cfg.trailing.available) S.opts.outro = false;
  await refreshJobs();
  route();
  askClaude();
  setInterval(askClaude, 4000);
})();
