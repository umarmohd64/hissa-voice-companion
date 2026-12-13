// HISSA client: onboarding, live household sync, and the voice-first flow.
import { api } from './api.js';
import { LANGS, fmt, getLang, setGrains, setLang, t } from './i18n.js';
import { Listener, Speaker } from './voice.js';
import * as V from './views.js';

const $ = (sel, root = document) => root.querySelector(sel);
const KEY = 'hissa.v2';
const S = {
  cfg: { languages: [], demo_code: 'HISSA-2048', capabilities: {}, demo_tools: true, grains: {} },
  session: null, state: null, pending: null, partial: null, history: [], wPartial: null, wPending: null, tab: 'overview', filter: 'all', orb: 'idle', busy: false,
  replyId: 0, lastEvent: 0, notice: '', ai: { used: false },
  settings: { theme: 'auto', ts: 1, voice: 'natural', listen: 'auto', hf: true },
};

// ───────────────────────────── persistence ─────────────────────────────
function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) || '{}');
    S.session = saved.session || null;
    Object.assign(S.settings, saved.settings || {});
    return saved.lang;
  } catch (e) { return null; }
}
const save = () => { try { localStorage.setItem(KEY, JSON.stringify({ session: S.session, lang: getLang(), settings: S.settings })); } catch (e) { /* private mode */ } };

function browserLang() {
  const code = (navigator.language || 'en').slice(0, 2).toLowerCase();
  return { hi: 'hi', mr: 'mr', gu: 'gu', bn: 'bn', ta: 'ta', te: 'te' }[code] || 'en';
}

// ───────────────────────────── small helpers ─────────────────────────────
const member = () => (S.state && S.state.members.find((m) => m.id === S.session.memberId)) || (S.state && S.state.members[0]);
const code = () => S.session.code;
const recogLocale = (lang) => (S.cfg.languages.find((l) => l.code === lang) || { recog: 'hi-IN' }).recog;
const vibrate = (ms = 10) => { if (navigator.vibrate) navigator.vibrate(ms); };

function toast(message, ms = 3200) {
  const el = document.createElement('div');
  el.className = 'toast';
  el.textContent = message;
  $('#toasts').appendChild(el);
  setTimeout(() => { el.classList.add('out'); setTimeout(() => el.remove(), 320); }, ms);
}

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); } catch (e) {
    const ta = document.createElement('textarea');
    ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); } finally { ta.remove(); }
  }
  toast(t('copied'));
}

function errText(err) {
  if (err.offline) return t('err_offline');
  return err.message && !/^HTTP \d+$/.test(err.message) ? err.message : t('err_generic');
}

// ───────────────────────────── settings ─────────────────────────────
function applySettings() {
  document.body.dataset.theme = S.settings.theme;
  document.documentElement.style.setProperty('--ts', String(S.settings.ts));
  const dark = S.settings.theme === 'dark' || (S.settings.theme === 'auto' && matchMedia('(prefers-color-scheme: dark)').matches);
  const meta = $('meta[name="theme-color"]');
  if (meta) meta.content = dark ? '#08120f' : '#155d4e';
}

// ───────────────────────────── chrome & rendering ─────────────────────────────
const NAV = [['talk', 'mic', 'nav_talk'], ['overview', 'grid', 'nav_overview'], ['ledger', 'list', 'nav_ledger'], ['family', 'users', 'nav_family'], ['help', 'help', 'nav_help']];

function currentView() { return document.body.dataset.view; }

function renderChrome() {
  const lang = LANGS.find((l) => l.code === getLang());
  $('#langLabel').textContent = lang ? lang.native : '';
  $('#settingsBtn').setAttribute('aria-label', t('settings'));
  $('#heardLabel').textContent = t('heard');
  $('#replyLabel').textContent = t('reply');
  $('#replayLabel').textContent = t('hear_again');
  $('#hfLabel').textContent = t('hands_free');
  $('#textInput').placeholder = t('type_ph');
  $('#textForm').setAttribute('aria-label', t('send'));
  $('#speakingAs').textContent = t('speaking_as');
  $('#aiBadgeText').textContent = t('ai_tag');
  $('#handsFree').checked = S.settings.hf;
  const tabs = NAV.slice(1);
  $('#tabs').innerHTML = tabs.map(([id, ic, key]) => `<button role="tab" data-action="tab" data-tab="${id}" aria-selected="${document.body.dataset.tab === id}">${V.icon(ic)} ${t(key)}</button>`).join('');
  const nav = $('#bottomNav');
  nav.hidden = !S.state;
  nav.innerHTML = NAV.map(([id, ic, key]) => `<button data-action="go" data-view="${id}" aria-label="${t(key)}" ${currentView() === id ? 'aria-current="page"' : ''}>${V.icon(ic)}<span>${t(key)}</span></button>`).join('');
  renderOrb();
  $('#fab').hidden = !S.state || currentView() === 'talk';
}

function renderHero() {
  const m = member();
  if (!m || !S.state) return;
  $('#hhName').textContent = S.state.household.name;
  $('#hello').textContent = t('hello', { name: m.name.split(' ')[0] });
  $('#demoBadge').textContent = t('simulated');
  $('#memberSelect').innerHTML = S.state.members.map((x) => `<option value="${V.esc(x.id)}" ${x.id === m.id ? 'selected' : ''}>${V.esc(x.name)} · ${V.esc(x.role)}</option>`).join('');
}

function renderPanels() {
  if (!S.state) return;
  $('#panelOverview').innerHTML = V.overview(S.state);
  $('#panelLedger').innerHTML = V.ledger(S.state, S.filter, S.ledgerAll);
  $('#panelFamily').innerHTML = V.family(S.state, S.session, S.cfg, LANGS);
  $('#panelHelp').innerHTML = V.help();
  animateCounts();
}

function animateCounts() {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  document.querySelectorAll('[data-count]').forEach((el) => {
    const target = Number(el.dataset.count) || 0;
    const t0 = performance.now();
    const tick = (now) => {
      const p = Math.min(1, (now - t0) / 900);
      el.textContent = fmt(target * (1 - (1 - p) ** 3));
      if (p < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });
}

function renderChips() {
  const chips = [['chip_collect', 'I collected 10 kg rice'], ['chip_left', 'how much ration is left'], ['chip_undo', 'undo the last entry'], ['chip_problem', 'the shopkeeper gave less ration'], ['chip_entitle', 'what is our monthly quota'], ['chip_caps', 'what can you do']];
  $('#chips').innerHTML = chips.map(([k, say]) => `<button type="button" data-action="chip" data-say="${V.esc(say)}" data-label="${V.esc(t(k))}">${V.esc(t(k))}</button>`).join('');
}

function renderPending() {
  const el = $('#pending');
  if (!S.pending) { el.classList.add('hidden'); el.innerHTML = ''; return; }
  el.innerHTML = V.pending(S.pending, S.pending.kind);
  el.classList.remove('hidden');
}

function renderAll() {
  renderChrome(); renderHero(); renderPanels(); renderPending(); renderChips(); renderThread();
  if (!$('#reply').textContent) setReply(t('ready_hint'));
}

// Everything said so far in this conversation, so HISSA (and the AI behind it) can follow "and wheat?" style follow-ups.
function pushHistory(userText, replyText) {
  S.history.push({ role: 'user', text: userText }, { role: 'assistant', text: replyText });
  if (S.history.length > 24) S.history.splice(0, S.history.length - 24);
  renderThread();
}

function renderThread() {
  const box = $('#thread');
  const earlier = S.history.slice(0, -2);
  box.classList.toggle('hidden', earlier.length === 0);
  if (!earlier.length) return;
  $('#threadSum').textContent = `${t('thread_title')} (${earlier.length / 2})`;
  $('#threadBody').innerHTML = earlier.map((turn) => `<p class="turn ${turn.role}"><b>${V.esc(turn.role === 'user' ? t('who_you') : t('who_hissa'))}</b> ${V.esc(turn.text)}</p>`).join('')
    + `<button type="button" class="link-btn" data-action="new-chat">${t('thread_clear')}</button>`;
}

function newConversation() {
  S.history = []; S.pending = null; S.partial = null;
  speaker.stop();
  setTranscript(''); setReply(t('ready_hint')); setStatus('');
  renderPending(); renderThread();
  toast(t('convo_cleared'));
}

function setReply(text, ai = { used: false }) {
  const reply = $('#reply');
  reply.textContent = text;
  S.ai = ai;
  const badge = $('#aiBadge');
  badge.classList.toggle('hidden', !ai.used);
  if (ai.used) badge.title = `AI: ${ai.provider || ''}`;
  const bubble = reply.closest('.bubble');
  bubble.style.animation = 'none'; void bubble.offsetWidth; bubble.style.animation = '';
}
const setTranscript = (text) => { const el = $('#transcript'); el.textContent = text; el.closest('.bubble').classList.toggle('hidden', !text); };
const setStatus = (text) => {
  $('#statusLine').textContent = text || '';
  const w = $('#wStatus');
  if (w && !$('#welcome').hidden && text) w.textContent = text;
};

function renderOrb() {
  const orb = $('#orb');
  orb.dataset.state = S.orb;
  const waiting = S.pending || S.partial || S.wPartial || S.wPending;
  const label = {
    idle: t('speak_tap'), listening: waiting ? t('say_yes_no') : t('listening'), thinking: t('thinking'), speaking: t('speaking'),
  }[S.orb];
  $('#orbLabel').textContent = label;
  orb.setAttribute('aria-label', S.orb === 'listening' ? t('tap_stop') : label);
  orb.setAttribute('aria-pressed', String(S.orb === 'listening'));
  // The same voice state is mirrored on the welcome mic and the floating mic used on other screens.
  const wMic = $('#wMic');
  if (wMic) { wMic.dataset.state = S.orb; $('#wMicLabel').textContent = S.orb === 'idle' ? t('w_speak') : label; }
  const fab = $('#fab');
  fab.dataset.state = S.orb;
  fab.setAttribute('aria-label', S.orb === 'listening' ? t('tap_stop') : t('speak_tap'));
}
function setOrb(state) { S.orb = state; renderOrb(); }

function applyState(state, { announce = false } = {}) {
  const old = S.state;
  S.state = state;
  if (!state.members.some((m) => m.id === S.session.memberId)) S.session.memberId = state.members[0].id;
  if (announce && old) {
    const fresh = state.activity.filter((e) => e.id > S.lastEvent && e.member_id !== S.session.memberId && ['collection_recorded', 'collection_removed', 'collection_corrected'].includes(e.type));
    if (fresh.length) toast(t('live_update', { who: fresh[0].member_name || '' }));
  }
  S.lastEvent = Math.max(S.lastEvent, ...state.activity.map((e) => e.id), 0);
  // Re-rendering restarts the ring animations, so skip it when nothing on the server changed.
  if (old && old.version === state.version && old.period.today === state.period.today && old.household.code === state.household.code) { save(); return; }
  renderHero(); renderPanels();
  save();
}

// ───────────────────────────── navigation ─────────────────────────────
function goView(view) {
  document.body.dataset.view = view;
  if (view !== 'talk') S.tab = view;
  document.body.dataset.tab = S.tab;
  renderChrome();
  window.scrollTo({ top: 0, behavior: 'smooth' });
}
function goTab(tab) {
  S.tab = tab;
  document.body.dataset.tab = tab;
  renderChrome();
}

// ───────────────────────────── sheets ─────────────────────────────
function openSheet(title, html) {
  $('#sheetTitle').textContent = title;
  $('#sheetBody').innerHTML = html;
  $('#sheetRoot').hidden = false;
  document.body.style.overflow = 'hidden';
  const first = $('#sheetBody input, #sheetBody button, #sheetBody select');
  if (first && matchMedia('(pointer:fine)').matches) first.focus();
}
function closeSheet() {
  $('#sheetRoot').hidden = true;
  document.body.style.overflow = '';
}

function langGrid(selected, action) {
  return LANGS.map((l) => `<button type="button" data-action="${action}" data-code="${l.code}" aria-pressed="${l.code === selected}">${V.esc(l.native)}${l.beta ? `<small>${t('beta')}</small>` : ''}</button>`).join('');
}

function showWelcome(error = '') {
  const el = $('#welcome');
  el.hidden = false;
  $('#app').hidden = true;
  $('#bottomNav').hidden = true;
  $('#welcomeBody').innerHTML = `<img class="welcome-logo" src="/static/logo.svg" alt="" width="84" height="84">
    <h1><b>HISSA<i>.</i></b>${t('welcome_title')}</h1><p>${t('welcome_sub')}</p>
    <div><p class="eyebrow" style="color:rgba(255,255,255,.7);margin-bottom:.5rem">${t('choose_language')}</p><div class="lang-grid" id="welcomeLangs">${langGrid(getLang(), 'w-lang')}</div></div>
    <div class="cta"><button class="btn primary mic-cta" id="wMic" type="button" data-action="w-voice" data-state="idle">${V.icon('mic')}<span id="wMicLabel">${t('w_speak')}</span></button>
      <p class="w-hint">${t('w_hint')}</p><p class="w-status" id="wStatus" aria-live="polite"></p><p class="w-reply" id="wReply" aria-live="polite"></p>
      <button class="btn quiet" data-action="w-demo">${t('try_demo')}</button><button class="btn quiet" data-action="w-create">${t('create_hh')}</button>
      <form class="join-row" data-form="join"><input name="code" placeholder="${t('join_ph')}" maxlength="20" autocomplete="off" aria-label="${t('join_hh')}"><button class="btn quiet" type="submit">${t('join_go')}</button></form>
      <p class="err" id="welcomeErr" role="alert">${V.esc(error)}</p></div>
    <p class="trust-line">${V.icon('shield')} ${t('trust_line')}</p>`;
}

function memberPicker(state) {
  const list = state.members.map((m) => `<button class="member" data-action="pick-member" data-id="${V.esc(m.id)}"><span class="avatar-i">${V.esc(V.initials(m.name))}</span><span><strong>${V.esc(m.name)}</strong><small>${V.esc(m.role)} · ${V.esc(m.location)}</small></span></button>`).join('');
  openSheet(t('who_are_you'), `<div class="members">${list}</div>
    <form class="form two" data-form="newmember"><div class="field"><label>${t('name')}</label><input name="name" required maxlength="40"></div>
    <div class="field"><label>${t('place')}</label><input name="location" required maxlength="40"></div>
    <div class="field" style="align-content:end"><button class="btn primary small" type="submit">${V.icon('plus')} ${t('add_member')}</button></div></form>`);
}

function createSheet() {
  const row = (i) => `<div class="form two" data-row><div class="field"><label>${t('name')}</label><input name="mname" required maxlength="40" value="${i === 0 ? '' : ''}"></div>
    <div class="field"><label>${t('role')}</label><input name="mrole" maxlength="24" value="${i === 0 ? 'Worker' : 'Mother'}"></div>
    <div class="field"><label>${t('place')}</label><input name="mloc" required maxlength="40"></div>
    <div class="field"><label>${t('language')}</label><select name="mlang">${LANGS.map((l) => `<option value="${l.code}" ${l.code === getLang() ? 'selected' : ''}>${V.esc(l.native)}</option>`).join('')}</select></div></div>`;
  openSheet(t('create_title'), `<form class="form" data-form="create"><div class="form two">
    <div class="field"><label>${t('hh_name')}</label><input name="name" required maxlength="60"></div><div class="field"><label>${t('state')}</label><input name="state" maxlength="40" value="Uttar Pradesh"></div>
    <div class="field"><label>${t('card_type')}</label><select name="card"><option value="PHH">${t('card_phh')}</option><option value="AAY">${t('card_aay')}</option></select></div>
    <div class="field"><label>${t('persons')}</label><input name="persons" type="number" min="1" max="20" value="4" inputmode="numeric"></div></div>
    <p class="eyebrow">${t('members_h')}</p><div id="memberRows">${row(0)}${row(1)}</div>
    <button type="button" class="btn quiet small" data-action="add-row">${V.icon('plus')} ${t('add_member')}</button>
    <label class="switch"><input type="checkbox" name="simulate" checked><span class="track"></span><b>${t('sim_feed')}</b></label>
    <p class="err" id="createErr" style="color:var(--warn)" role="alert"></p><button class="btn primary" type="submit">${t('create_go')}</button></form>`);
}

function langSheet() {
  S.sheet = 'lang';
  openSheet(t('choose_language'), `<div class="opt-row">${LANGS.map((l) => `<button type="button" data-action="set" data-group="lang" data-value="${l.code}" aria-pressed="${l.code === getLang()}">${V.esc(l.native)}${l.beta ? ` <small>${t('beta')}</small>` : ''}</button>`).join('')}</div>`);
}

function settingsSheet() {
  S.sheet = 'settings';
  const opt = (group, value, label, current) => `<button type="button" data-action="set" data-group="${group}" data-value="${value}" aria-pressed="${String(current) === String(value)}">${label}</button>`;
  const ai = S.cfg.capabilities.ai_nlu ? t('ai_on', { p: (S.cfg.ai_providers || []).join(', ') || 'AI' }) : t('ai_off');
  openSheet(t('settings'), `
    <div class="opt-group"><b>${t('choose_language')}</b><div class="opt-row">${LANGS.map((l) => opt('lang', l.code, V.esc(l.native), getLang())).join('')}</div></div>
    <div class="opt-group"><b>${t('theme')}</b><div class="opt-row">${opt('theme', 'auto', t('theme_auto'), S.settings.theme)}${opt('theme', 'light', t('theme_light'), S.settings.theme)}${opt('theme', 'dark', t('theme_dark'), S.settings.theme)}</div></div>
    <div class="opt-group"><b>${t('text_size')}</b><div class="opt-row">${opt('ts', 1, 'A', S.settings.ts)}${opt('ts', 1.12, 'A+', S.settings.ts)}${opt('ts', 1.25, 'A++', S.settings.ts)}</div></div>
    <div class="opt-group"><b>${t('voice_engine')}</b><div class="opt-row">${opt('voice', 'natural', t('voice_natural'), S.settings.voice)}${opt('voice', 'device', t('voice_device'), S.settings.voice)}${opt('voice', 'off', t('voice_off'), S.settings.voice)}</div></div>
    <div class="opt-group"><b>${t('listen_mode')}</b><div class="opt-row">${opt('listen', 'auto', t('listen_auto'), S.settings.listen)}${opt('listen', 'browser', t('listen_browser'), S.settings.listen)}${opt('listen', 'ai', t('listen_ai'), S.settings.listen)}</div></div>
    <div class="trust">${V.icon('zap')}<p><b>${t('ai_status')}:</b> ${V.esc(ai)}<br>${t('handsfree_desc')}</p></div>`);
}

async function openGrievance(category = 'other', pack = null) {
  try {
    pack = pack || await api.get(`/api/households/${code()}/grievance?member_id=${encodeURIComponent(S.session.memberId)}&category=${category}`);
  } catch (err) { toast(errText(err)); return; }
  openSheet(t('grievance_title'), `<p class="hint">${t('grievance_hint')}</p><pre class="pre" id="packText">${V.esc(pack.text)}</pre>
    <div class="actions"><button class="btn primary" data-action="copy-pack">${V.icon('copy')} ${t('copy_text')}</button><a class="btn quiet" href="tel:1967">${V.icon('phone')} ${t('call')}</a>
    <a class="btn quiet" target="_blank" rel="noopener" href="https://wa.me/919868200445?text=${encodeURIComponent(pack.text)}">${V.icon('whatsapp')} ${t('whatsapp')}</a></div>`);
}

// ───────────────────────────── household entry ─────────────────────────────
async function enter(houseCode, memberId = null) {
  const state = await api.get(`/api/households/${encodeURIComponent(houseCode)}/state`);
  S.session = { code: state.household.code, memberId: memberId || (S.session && S.session.code === state.household.code ? S.session.memberId : null) || state.members[0].id };
  S.pending = null; S.partial = null; S.history = []; S.wPartial = null; S.wPending = null;
  $('#welcome').hidden = true;
  $('#app').hidden = false;
  S.state = state;
  S.lastEvent = Math.max(0, ...state.activity.map((e) => e.id));
  applyState(state);
  renderAll();
  setTranscript('');
  save();
}

async function joinCode(raw) {
  const clean = String(raw || '').trim().toUpperCase();
  if (!clean) return;
  try {
    const out = await api.post('/api/households/join', { code: clean });
    S.session = { code: out.code, memberId: null };
    $('#welcome').hidden = true;
    $('#app').hidden = false;
    S.state = out.state;
    S.session.memberId = out.state.members[0].id;
    renderAll();
    memberPicker(out.state);
  } catch (err) {
    const msg = err.status === 404 ? t('err_join') : errText(err);
    if ($('#welcome').hidden) toast(msg); else $('#welcomeErr').textContent = msg;
  }
}

// ───────────────────────────── voice flow ─────────────────────────────
const listener = new Listener({
  mode: () => S.settings.listen,
  aiAvailable: () => Boolean(S.cfg.capabilities.ai_stt),
  locale: () => recogLocale(getLang()),
  aiLang: () => getLang(),
  onState: (s) => { if (s === 'idle') { if (S.orb !== 'speaking' && !S.busy) setOrb('idle'); } else setOrb(s); },
  onInterim: (text) => setTranscript(text),
  onFinal: (text) => {
    if (!$('#welcome').hidden) { runWelcome(text); return; }
    setTranscript(text); runTranscript(text);
  },
  onError: (key) => {
    // In hands-free mode a silent timeout just means "not answered yet": keep the confirmation and say how to answer.
    const waiting = S.pending || S.partial || S.wPartial || S.wPending;
    setStatus((key === 'err_no_speech' && waiting) ? t('say_yes_no') : t(key));
    if (key === 'err_mic_blocked' || key === 'err_no_recog' || key === 'err_insecure') toast(t(key), 6000);
    if (matchMedia('(pointer:fine)').matches) $('#textInput').focus({ preventScroll: true });
  },
  onLevel: (v) => $('#orb').style.setProperty('--level', String(v)),
});

const speaker = new Speaker({
  pref: () => S.settings.voice,
  neuralOk: () => Boolean(S.cfg.capabilities.neural_tts),
  recogLocale,
  onNotice: (key) => { S.notice = key; const n = $('#voiceNotice'); n.textContent = key ? t(key) : ''; n.classList.toggle('hidden', !key); },
  onState: (speaking) => { if (speaking) setOrb('speaking'); else if (S.orb === 'speaking') setOrb('idle'); },
});

// Safari/iOS only allow sound that was primed during a tap.
document.addEventListener('pointerdown', () => speaker.unlock(), { once: true });

async function startListening() {
  speaker.stop();
  setStatus('');
  await listener.start();
}

function onOrb() {
  vibrate(12);
  if (S.orb === 'listening') { listener.stop(); return; }
  if (S.orb === 'thinking') return;
  startListening();
}

async function speakReply(text, lang) {
  const id = ++S.replyId;
  S.lastReplyLang = lang;
  await speaker.say(text, lang);
  if (id !== S.replyId || !S.settings.hf || listener.active || S.busy) return;
  if (S.pending || S.partial || S.wPartial || S.wPending) setTimeout(() => { if (id === S.replyId && !listener.active && S.orb === 'idle') startListening(); }, 250);
}

// ───────────────────────────── voice onboarding (before a household exists) ─────────────────────────────
function wShow(text) { const el = $('#wReply'); if (el) el.textContent = text; }

async function runWelcome(text) {
  text = String(text || '').trim();
  if (!text || S.busy) return;
  S.busy = true;
  setOrb('thinking');
  const heard = $('#wStatus');
  if (heard) heard.textContent = `“${text}”`;
  try {
    const resp = await api.post('/api/welcome/command', { transcript: text, language: getLang(), context: { partial: S.wPartial, pending: S.wPending } }, { timeout: 20000 });
    S.wPartial = resp.partial; S.wPending = resp.pending;
    const a = resp.action;
    if (a && a.type === 'language') { setLang(a.language); save(); showWelcome(); }
    wShow(resp.response);
    S.busy = false;
    if (a && a.type === 'demo') { speakReply(resp.response, resp.lang); await actions['w-demo'](); return; }
    if (a && a.type === 'join') { speakReply(resp.response, resp.lang); await joinCode(a.code); return; }
    if (a && a.type === 'focus_join') { const input = $('.join-row input'); if (input) input.focus(); }
    if (a && a.type === 'created') {
      S.wPartial = null; S.wPending = null;
      await enter(a.code, a.member_id);
      setReply(resp.response);
      goView('family');
      toast(a.code, 8000);
    }
    speakReply(resp.response, resp.lang || getLang());
  } catch (err) {
    S.busy = false;
    wShow(errText(err));
    setStatus(errText(err));
  } finally {
    S.busy = false;
    if (S.orb === 'thinking') setOrb('idle');
  }
}

async function runTranscript(text, { display } = {}) {
  text = String(text || '').trim();
  if (!text || S.busy || !S.session) return;
  S.busy = true;
  setTranscript(display || text);
  setStatus('');
  setOrb('thinking');
  try {
    const resp = await api.post(`/api/households/${encodeURIComponent(code())}/command`, {
      transcript: text, member_id: S.session.memberId, language: getLang(),
      context: { pending: S.pending, partial: S.partial, history: S.history.slice(-6) },
    }, { timeout: 25000 });
    applyResponse(resp);
    pushHistory(text, resp.response);
  } catch (err) {
    setStatus(errText(err));
    setReply(errText(err));
  } finally {
    S.busy = false;
    if (S.orb === 'thinking') setOrb('idle');
  }
}

// What the screen does for spoken commands: switch speaker, change display, call, open WhatsApp, share, download.
const TEXT_STEPS = [1, 1.12, 1.25];

function applyVoiceSetting(s) {
  if (s.theme) S.settings.theme = s.theme;
  if (s.ts === 'up' || s.ts === 'down') {
    const at = Math.max(0, TEXT_STEPS.indexOf(S.settings.ts));
    S.settings.ts = TEXT_STEPS[Math.min(TEXT_STEPS.length - 1, Math.max(0, at + (s.ts === 'up' ? 1 : -1)))];
  }
  if (typeof s.hf === 'boolean') S.settings.hf = s.hf;
  if (s.voice) S.settings.voice = s.voice;
  applySettings(); save(); renderChrome();
  if (s.voice === 'off') speaker.stop();
}

function switchLanguage(codeValue) {
  setLang(codeValue);
  save();
  renderChrome(); renderHero(); renderPanels(); renderChips(); renderThread();
}

function runUi(ui) {
  if (!ui) return null;
  if (ui.member_id && S.session) { S.session.memberId = ui.member_id; save(); renderHero(); renderPanels(); }
  if (ui.setting) applyVoiceSetting(ui.setting);
  if (ui.toast) toast(ui.toast, 7000);
  if (ui.download && S.session) window.location.href = `/api/households/${encodeURIComponent(code())}/export.csv`;
  if (ui.share) actions.share();
  // Calls and WhatsApp leave the page, so they wait until HISSA has finished speaking.
  if (ui.call) return () => { toast(ui.call, 6000); window.location.href = `tel:${ui.call}`; };
  if (ui.open) return () => { window.location.href = ui.open; };
  return null;
}

function applyResponse(resp) {
  if (resp.state) applyState(resp.state);
  if (resp.ui && resp.ui.language) switchLanguage(resp.ui.language);
  if (resp.draft) { S.pending = resp.draft; S.partial = null; }
  else if (resp.keep_pending) { /* keep the current confirmation open */ }
  else if (resp.partial) { S.partial = resp.partial; S.pending = null; }
  else { S.pending = null; S.partial = null; }
  setReply(resp.response, resp.ai || { used: false });
  renderPending();
  if (resp.intent === 'saved' || resp.intent === 'undone') { vibrate([20, 40, 20]); setStatus(''); }
  // A confirmation must be visible, and an answer given from another screen still reaches the user.
  if (resp.draft && currentView() !== 'talk') goView('talk');
  else if (currentView() !== 'talk') toast(resp.response, 6000);
  if (resp.ui && resp.ui.view) goView(resp.ui.view);
  if (resp.sheet && resp.sheet.type === 'grievance') openGrievance(resp.sheet.pack.category, resp.sheet.pack);
  const after = runUi(resp.ui);
  const speaking = speakReply(resp.response, resp.lang || getLang());
  if (after) speaking.then(() => setTimeout(after, 300));
  if (resp.draft) $('#pending').scrollIntoView({ block: 'nearest', behavior: 'smooth' });
}

async function confirmPending() {
  if (!S.pending || S.busy) return;
  S.busy = true;
  setOrb('thinking');
  try {
    const resp = await api.post(`/api/households/${encodeURIComponent(code())}/confirm`, { draft: S.pending, language: getLang() });
    S.pending = null; S.partial = null;
    applyResponse({ ...resp, draft: null });
    pushHistory('yes', resp.response);
  } catch (err) {
    setStatus(errText(err));
    toast(errText(err));
  } finally {
    S.busy = false;
    if (S.orb === 'thinking') setOrb('idle');
  }
}

async function cancelPending() {
  if (!S.pending) return;
  await runTranscript('no', { display: t('cancel_btn') });
}

// ───────────────────────────── actions ─────────────────────────────
async function setLanguage(codeValue) {
  setLang(codeValue);
  save();
  speaker.stop();
  if (S.state) { renderAll(); setReply(t('ready_hint')); } else showWelcome();
  renderChrome();
}

async function refresh() {
  if (!S.session) return;
  applyState(await api.get(`/api/households/${encodeURIComponent(code())}/state`));
}

const actions = {
  'w-voice': () => onOrb(),
  fab: () => onOrb(),
  'w-lang': (el) => { setLanguage(el.dataset.code); },
  'w-demo': () => enter(S.cfg.demo_code, 'ramesh').catch((e) => showWelcome(errText(e))),
  'w-create': () => createSheet(),
  tab: (el) => goTab(el.dataset.tab),
  go: (el) => (el.dataset.view === 'talk' ? goView('talk') : goView(el.dataset.view)),
  chip: (el) => runTranscript(el.dataset.say, { display: el.dataset.label }),
  ask: (el) => { goView('talk'); runTranscript(el.dataset.say, { display: el.dataset.label }); },
  'new-chat': () => newConversation(),
  confirm: () => confirmPending(),
  cancel: () => cancelPending(),
  filter: (el) => { S.filter = el.dataset.filter; $('#panelLedger').innerHTML = V.ledger(S.state, S.filter, S.ledgerAll); },
  'show-all': () => { S.ledgerAll = !S.ledgerAll; $('#panelLedger').innerHTML = V.ledger(S.state, S.filter, S.ledgerAll); },
  member: (el) => { S.session.memberId = el.dataset.id; save(); renderHero(); renderPanels(); },
  'pick-member': (el) => { S.session.memberId = el.dataset.id; closeSheet(); enter(S.session.code, el.dataset.id); },
  'copy-code': () => copyText(S.state.household.code),
  'copy-link': () => copyText(`${location.origin}/?join=${S.state.household.code}`),
  'copy-pack': () => copyText($('#packText').textContent),
  share: async () => {
    const url = `${location.origin}/?join=${S.state.household.code}`;
    if (navigator.share) { try { await navigator.share({ title: 'HISSA', text: S.state.household.name, url }); return; } catch (e) { /* cancelled */ } }
    copyText(url);
  },
  grievance: (el) => openGrievance(el.dataset.cat || 'other'),
  undo: async (el) => {
    try { applyState(await api.post(`/api/households/${encodeURIComponent(code())}/undo`, { batch_id: el.dataset.batch, member_id: S.session.memberId })); toast(t('undo')); } catch (e) { toast(errText(e)); }
  },
  reset: async () => {
    if (!confirm(t('reset_confirm'))) return;
    try { applyState(await api.post(`/api/households/${encodeURIComponent(code())}/reset`, {})); S.pending = null; renderPending(); } catch (e) { toast(errText(e)); }
  },
  'switch-hh': () => { S.session = null; S.state = null; save(); showWelcome(); },
  'add-row': () => {
    const rows = $('#memberRows');
    if (rows.children.length >= 6) return;
    rows.insertAdjacentHTML('beforeend', rows.children[1].outerHTML.replace(/value="[^"]*"/g, (m) => (m.includes('Mother') ? 'value="Member"' : m)));
  },
  set: (el) => {
    const { group, value } = el.dataset;
    if (group === 'lang') { setLanguage(value); if (S.sheet === 'settings') settingsSheet(); else closeSheet(); return; }
    S.settings[group] = group === 'ts' ? Number(value) : value;
    applySettings(); save(); settingsSheet();
  },
};

document.addEventListener('click', (event) => {
  const el = event.target.closest('[data-action]');
  if (!el || !actions[el.dataset.action]) return;
  event.preventDefault();
  actions[el.dataset.action](el);
});

async function submitForm(form) {
  const f = new FormData(form);
  const kind = form.dataset.form;
  try {
    if (kind === 'join') await joinCode(f.get('code'));
    else if (kind === 'newmember') {
      const out = await api.post(`/api/households/${encodeURIComponent(S.session.code)}/members`, { name: f.get('name'), location: f.get('location'), role: 'Member', language: getLang() });
      closeSheet(); await enter(S.session.code, out.member.id);
    } else if (kind === 'create') {
      const members = [...form.querySelectorAll('[data-row]')].map((r, i) => ({
        name: r.querySelector('[name=mname]').value, role: r.querySelector('[name=mrole]').value || 'Member',
        location: r.querySelector('[name=mloc]').value, language: r.querySelector('[name=mlang]').value, is_home: i > 0,
      }));
      const out = await api.post('/api/households', { name: f.get('name'), home_state: f.get('state') || 'India', card_type: f.get('card'), persons: Number(f.get('persons')) || 4, members, simulate: f.get('simulate') === 'on' });
      closeSheet(); await enter(out.code, 'm1'); toast(out.code, 6000); goView('family');
    } else if (kind === 'member') {
      const out = await api.post(`/api/households/${encodeURIComponent(code())}/members`, { name: f.get('name'), role: f.get('role') || 'Member', location: f.get('location'), language: f.get('language') });
      applyState(out.state); toast(t('saved'));
    } else if (kind === 'entitlements') {
      const body = {};
      ['rice', 'wheat', 'millet', 'sugar', 'dal'].forEach((c) => { body[c] = Number(f.get(c)) || 0; });
      applyState(await api.put(`/api/households/${encodeURIComponent(code())}/entitlements`, body)); toast(t('saved'));
    } else if (kind === 'official') {
      applyState(await api.post(`/api/households/${encodeURIComponent(code())}/official`, { commodity: f.get('commodity'), quantity: Number(f.get('quantity')), location: f.get('location') })); toast(t('saved'));
    }
  } catch (err) {
    const target = $('#createErr') || $('#welcomeErr');
    if (kind === 'create' && target) target.textContent = errText(err); else toast(errText(err));
  }
}
document.addEventListener('submit', (event) => {
  const form = event.target.closest('form[data-form]');
  if (!form) return;
  event.preventDefault();
  submitForm(form);
});

$('#textForm').addEventListener('submit', (event) => {
  event.preventDefault();
  const input = $('#textInput');
  const value = input.value;
  input.value = '';
  runTranscript(value);
});
$('#orb').addEventListener('click', onOrb);
$('#replay').addEventListener('click', () => { const text = $('#reply').textContent; if (text) speaker.say(text, S.lastReplyLang || getLang()); });
$('#handsFree').addEventListener('change', (e) => { S.settings.hf = e.target.checked; save(); });
$('#memberSelect').addEventListener('change', (e) => { S.session.memberId = e.target.value; save(); renderHero(); renderPanels(); });
$('#langBtn').addEventListener('click', langSheet);
$('#settingsBtn').addEventListener('click', settingsSheet);
$('#hhPill').addEventListener('click', () => goView('family'));
$('#sheetClose').addEventListener('click', closeSheet);
$('#sheetScrim').addEventListener('click', closeSheet);
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !$('#sheetRoot').hidden) closeSheet(); });
document.addEventListener('visibilitychange', () => { if (document.hidden) { speaker.stop(); listener.cancel(); setOrb('idle'); } else if (S.session) refresh().catch(() => {}); });

// ───────────────────────────── live sync ─────────────────────────────
setInterval(async () => {
  if (document.hidden || !S.session || !S.state || S.busy) return;
  try {
    const { version } = await api.get(`/api/households/${encodeURIComponent(code())}/version`, { timeout: 5000 });
    if (version !== S.state.version) applyState(await api.get(`/api/households/${encodeURIComponent(code())}/state`), { announce: true });
  } catch (err) { /* offline: try again next tick */ }
}, 3500);

// ───────────────────────────── boot ─────────────────────────────
async function boot() {
  const savedLang = load();
  setLang(savedLang || browserLang());
  applySettings();
  try {
    S.cfg = { ...S.cfg, ...(await api.get('/api/config')) };
    const health = await api.get('/api/health').catch(() => null);
    S.cfg.ai_providers = health ? health.ai.providers : [];
  } catch (err) { /* the welcome screen still works; calls will show offline errors */ }
  setGrains(S.cfg.grains);
  document.body.dataset.tab = S.tab;
  const join = new URL(location.href).searchParams.get('join');
  if (join) { history.replaceState(null, '', location.pathname); showWelcome(); await joinCode(join); return; }
  if (S.session) {
    try { await enter(S.session.code, S.session.memberId); return; } catch (err) { S.session = null; }
  }
  showWelcome();
}
boot();
