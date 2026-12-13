// Pure view functions: state in, HTML out. All user-supplied text is escaped.
import { fmt, fmtDate, fmtMonth, getLang, grainName, grainTitle, t } from './i18n.js';

export const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
export const icon = (name, cls = '') => `<svg class="ico ${cls}" aria-hidden="true"><use href="#i-${name}"/></svg>`;

const GRAIN_LETTER = { rice: 'R', wheat: 'W', millet: 'M', sugar: 'S', dal: 'D' };
const kg = (n) => `${fmt(n)} ${t('kg')}`;
export const items = (list) => list.map((i) => `${kg(i.quantity)} ${esc(grainName(i.commodity))}`).join(', ');

export function initials(name) {
  return String(name || '?').split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]).join('').toUpperCase();
}

export function ago(iso) {
  const sec = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
  if (!Number.isFinite(sec)) return '';
  const rtf = new Intl.RelativeTimeFormat(`${getLang() === 'bho' ? 'hi' : getLang()}-IN-u-nu-latn`, { numeric: 'auto' });
  if (sec < 60) return rtf.format(0, 'second');
  if (sec < 3600) return rtf.format(-Math.round(sec / 60), 'minute');
  if (sec < 86400) return rtf.format(-Math.round(sec / 3600), 'hour');
  return rtf.format(-Math.round(sec / 86400), 'day');
}

function ring(b, c) {
  const e = b.entitlement || 1;
  const R1 = 52, R2 = 39, L1 = 2 * Math.PI * R1, L2 = 2 * Math.PI * R2;
  const off = Math.max(0, Math.min(1, b.official_remaining / e));
  const fam = Math.max(0, Math.min(1, b.family_remaining / e));
  return `<div class="ring-wrap"><svg class="ring-svg" viewBox="0 0 120 120" role="img" aria-label="${esc(grainName(c))}">
    <circle class="track" cx="60" cy="60" r="${R1}"/><circle class="track" cx="60" cy="60" r="${R2}"/>
    <circle class="off" cx="60" cy="60" r="${R1}" style="--len:${L1};--to:${L1 * (1 - off)}"/>
    <circle class="fam" cx="60" cy="60" r="${R2}" style="--len2:${L2};--to2:${L2 * (1 - fam)}"/></svg>
    <div class="ring-center"><b data-count="${b.official_remaining}">${fmt(b.official_remaining)}</b><span>${t('kg')}</span></div></div>`;
}

function insight(i) {
  const L = {
    pattern: () => ({ ic: 'alert', text: t('ins_pattern', { place: esc(i.location), grain: esc(grainTitle(i.commodity)), avg: fmt(i.avg), count: i.count, checked: i.checked }), cta: true }),
    month_end: () => ({ ic: 'calendar', text: t('ins_month_end', { n: i.days, items: items(i.items) }) }),
    over: () => ({ ic: 'alert', text: t('ins_over', { grain: esc(grainTitle(i.commodity)), over: fmt(i.over) }) }),
    all_collected: () => ({ ic: 'check', text: t('ins_all_collected') }),
    awaiting: () => ({ ic: 'info', text: t('ins_awaiting', { n: i.count }) }),
    all_match: () => ({ ic: 'shield', text: t('ins_all_match') }),
  }[i.id];
  if (!L) return '';
  const v = L();
  return `<div class="insight ${i.level}"><span class="ic">${icon(v.ic)}</span><div><p>${v.text}</p>${v.cta ? `<button class="btn quiet small" data-action="grievance" data-cat="short">${t('prepare_complaint')}</button>` : ''}</div></div>`;
}

export function chart(data) {
  const W = 560, H = 210, pad = 28, base = H - 30;
  const max = Math.max(1, ...data.flatMap((d) => [d.entitlement, d.official, d.reported])) * 1.12;
  const y = (v) => base - (v / max) * (base - 12);
  const step = (W - pad * 2) / data.length;
  let bars = '';
  data.forEach((d, i) => {
    const x = pad + i * step + step * 0.16, w = step * 0.31;
    bars += `<rect class="bar-off" x="${x}" y="${y(d.official)}" width="${w}" height="${base - y(d.official)}" rx="5"><title>${t('legend_off')} ${kg(d.official)}</title></rect>
      <rect class="bar-rep" x="${x + w + 3}" y="${y(d.reported)}" width="${w}" height="${base - y(d.reported)}" rx="5"><title>${t('legend_rep')} ${kg(d.reported)}</title></rect>
      <text x="${pad + i * step + step / 2}" y="${H - 9}" text-anchor="middle">${esc(fmtMonth(d.month, false))}</text>`;
  });
  const ent = data[0] ? y(data[0].entitlement) : base;
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${t('chart_title')}">
    <line class="ent-line" x1="${pad}" x2="${W - pad}" y1="${ent}" y2="${ent}"/>${bars}</svg>
    <div class="pills" style="margin-top:.5rem"><span class="pill"><span class="dot off"></span>${t('legend_off')}</span><span class="pill gold"><span class="dot fam"></span>${t('legend_rep')}</span><span class="pill" style="background:var(--surface-2);color:var(--muted)"><span class="dot ent"></span>${t('legend_ent')}</span></div>`;
}

export function overview(s) {
  const rings = Object.entries(s.balances).filter(([, b]) => b.entitlement > 0).map(([c, b]) => `
    <article class="card ring-card">${ring(b, c)}
      <div class="ring-info"><h3>${esc(grainTitle(c))}</h3><small>${t('of_kg', { n: fmt(b.entitlement) })}</small>
        <div class="legend"><div><span class="dot off"></span>${t('official_left')} <b>${kg(b.official_remaining)}</b></div>
        <div><span class="dot fam"></span>${t('family_left')} <b>${kg(b.family_remaining)}</b></div></div>
        <div class="safe ${b.safe_to_collect > 0 ? '' : 'zero'}">${icon('shield')} <span>${t('safe_collect')}:&nbsp;<b style="white-space:nowrap">${kg(b.safe_to_collect)}</b></span></div></div></article>`).join('');
  const ins = s.insights.map(insight).join('') || `<div class="insight"><span class="ic">${icon('info')}</span><p>${t('ins_none')}</p></div>`;
  return `<div class="month-head"><div><p class="eyebrow">${t('this_month')}</p><h2>${esc(fmtMonth(s.period.month))}</h2></div>
      <div class="pills"><span class="pill">${icon('calendar')} ${t('days_left', { n: s.period.days_left })}</span><span class="pill gold">${t('simulated')}</span></div></div>
    <div class="rings">${rings}</div>
    <div class="card"><div class="card-head"><h3>${t('insights')}</h3></div><div class="insights">${ins}</div></div>
    <div class="card"><div class="card-head"><h3>${t('chart_title')}</h3></div>${chart(s.chart)}</div>
    <div class="actions"><button class="btn quiet" data-action="grievance" data-cat="other">${icon('shield')} ${t('prepare_complaint')}</button>
      <a class="btn quiet" href="/api/households/${encodeURIComponent(s.household.code)}/export.csv" download>${icon('download')} ${t('export_csv')}</a></div>`;
}

function matchPill(m) {
  if (m.status === 'matched') return `<span class="status-pill ok">${t('match_ok')}</span>`;
  if (m.status === 'differs') return `<span class="status-pill warn">${t('match_diff', { n: fmt(Math.abs(m.difference)), dir: m.difference < 0 ? t('dir_below') : t('dir_above') })}</span>`;
  return `<span class="status-pill wait">${t('match_wait')}</span>`;
}

export function ledger(s, filter, expanded = false) {
  const LIMIT = 8;
  const seen = new Set();
  const repRows = filter === 'official' ? [] : s.reported;
  const offRows = filter === 'family' ? [] : s.official;
  const repShown = expanded ? repRows : repRows.slice(0, LIMIT);
  const offShown = expanded ? offRows : offRows.slice(0, LIMIT);
  const rep = repShown.map((r, idx) => {
    const first = !seen.has(r.batch_id);
    seen.add(r.batch_id);
    const undo = first && !r.seeded ? `<button class="btn quiet small" data-action="undo" data-batch="${esc(r.batch_id)}">${icon('undo')} ${t('undo')}</button>` : '';
    return `<div class="row" style="animation-delay:${Math.min(idx, 10) * 22}ms"><span class="badge-dot">${GRAIN_LETTER[r.commodity] || '·'}</span>
      <div><strong>${esc(grainTitle(r.commodity))} · ${esc(r.location)}</strong><small>${esc(fmtDate(r.transaction_date))} · ${t('by_who', { who: esc(r.member_name) })}</small>${matchPill(r.match)}</div>
      <div class="qty"><b>${kg(r.quantity)}</b>${undo}</div></div>`;
  }).join('');
  const off = offShown.map((o, idx) => `<div class="row off" style="animation-delay:${Math.min(idx, 10) * 22}ms"><span class="badge-dot">${GRAIN_LETTER[o.commodity] || '·'}</span>
      <div><strong>${esc(grainTitle(o.commodity))} · ${esc(o.location)}</strong><small>${esc(fmtDate(o.transaction_date))} · ${esc(o.shop_name)}</small><span class="status-pill wait">${t('official_tag')}</span></div>
      <div class="qty"><b>${kg(o.quantity)}</b></div></div>`).join('');
  const btn = (k, label) => `<button data-action="filter" data-filter="${k}" aria-pressed="${filter === k}">${label}</button>`;
  const head = (label, count) => (count ? `<p class="eyebrow rows-head">${label} · ${count}</p>` : '');
  const more = (repRows.length > LIMIT || offRows.length > LIMIT)
    ? `<div class="actions" style="margin-top:.8rem"><button class="btn quiet small" data-action="show-all">${expanded ? t('show_less') : t('show_all')}</button></div>` : '';
  return `<div class="card"><div class="card-head"><h2>${t('ledger_title')}</h2><div class="seg">${btn('all', t('filter_all'))}${btn('family', t('filter_family'))}${btn('official', t('filter_official'))}</div></div>
    <div class="rows">${head(t('filter_family'), repRows.length)}${rep}${head(t('filter_official'), offRows.length)}${off}${rep || off ? '' : `<p class="empty">${t('empty_ledger')}</p>`}</div>${more}
    ${s.removed_count ? `<p class="hint" style="margin-top:.8rem">${t('removed_note', { n: s.removed_count })}</p>` : ''}</div>`;
}

const eventText = (e) => {
  const d = e.data || {};
  const who = esc(e.member_name || '');
  const map = {
    collection_recorded: () => t('act_recorded', { who, items: items(d.items || []), place: esc(d.location) }),
    collection_removed: () => t('act_removed', { who, items: items(d.items || []) }),
    collection_corrected: () => t('act_corrected', { who, items: items(d.items || []) }),
    member_joined: () => t('act_joined', { who: esc(d.name || who) }),
    grievance_prepared: () => t('act_grievance', { who }),
    official_simulated: () => t('act_official', { items: items([{ commodity: d.commodity, quantity: d.quantity }]), place: esc(d.location) }),
  };
  return (map[e.type] || (() => ''))();
};

export function family(s, session, cfg, langs) {
  const members = s.members.map((m) => `<button class="member" data-action="member" data-id="${esc(m.id)}" aria-pressed="${m.id === session.memberId}">
      <span class="avatar-i">${esc(initials(m.name))}</span><span><strong>${esc(m.name)}</strong><small>${esc(m.role)} · ${esc(m.location)} · ${m.is_home ? t('at_home') : t('away')}</small></span></button>`).join('');
  const langOpts = langs.map((l) => `<option value="${l.code}">${esc(l.native)}</option>`).join('');
  const ent = s.household && s.commodities ? ['rice', 'wheat', 'millet', 'sugar', 'dal'].map((c) => {
    const cur = (s.commodities.find((x) => x.key === c) || {}).entitlement ?? 0;
    return `<div class="field"><label for="ent-${c}">${esc(grainTitle(c))}</label><input id="ent-${c}" name="${c}" type="number" min="0" max="200" step="0.5" value="${cur}" inputmode="decimal"></div>`;
  }).join('') : '';
  const feed = s.activity.length ? s.activity.map((e) => `<li><span>${eventText(e)}</span><time>${esc(ago(e.ts))}</time></li>`).join('') : `<li>${t('no_activity')}</li>`;
  const demo = cfg.demo_tools ? `<div class="card"><div class="card-head"><h3>${t('demo_tools')}</h3></div><p class="hint" style="margin-bottom:.8rem">${t('demo_tools_sub')}</p>
      <form class="form two" data-form="official"><div class="field"><label for="sg">${t('add')}</label><select id="sg" name="commodity">${['rice', 'wheat', 'millet', 'sugar', 'dal'].map((c) => `<option value="${c}">${esc(grainTitle(c))}</option>`).join('')}</select></div>
      <div class="field"><label for="sq">${t('kg')}</label><input id="sq" name="quantity" type="number" min="0.5" max="200" step="0.5" value="10" required inputmode="decimal"></div>
      <div class="field"><label for="sp">${t('place')}</label><input id="sp" name="location" value="${esc((s.members.find((m) => m.id === session.memberId) || s.members[0]).location)}" required maxlength="40"></div>
      <div class="field" style="align-content:end"><button class="btn primary small" type="submit">${t('sim_add')}</button></div></form>
      <div class="actions" style="margin-top:.9rem"><button class="btn danger small" data-action="reset">${icon('undo')} ${t('reset_demo')}</button></div></div>` : '';
  return `<div class="card"><div class="card-head"><h2>${t('family_title')}</h2><span class="pill">${esc(s.household.name)}</span></div><div class="members">${members}</div></div>
    <div class="card"><div class="card-head"><h3>${t('invite_title')}</h3></div><p class="hint" style="margin-bottom:.8rem">${t('invite_sub')}</p>
      <div class="code-box"><code>${esc(s.household.code)}</code><div class="actions"><button class="btn quiet small" data-action="copy-code">${icon('copy')} ${t('copy_code')}</button>
      <button class="btn quiet small" data-action="copy-link">${icon('copy')} ${t('copy_link')}</button><button class="btn primary small" data-action="share">${icon('share')} ${t('share')}</button></div></div></div>
    <div class="card"><div class="card-head"><h3>${t('add_member')}</h3></div><form class="form two" data-form="member">
      <div class="field"><label for="mn">${t('name')}</label><input id="mn" name="name" required maxlength="40"></div>
      <div class="field"><label for="mr">${t('role')}</label><input id="mr" name="role" maxlength="24" placeholder="Worker / Mother"></div>
      <div class="field"><label for="mp">${t('place')}</label><input id="mp" name="location" required maxlength="40"></div>
      <div class="field"><label for="ml">${t('language')}</label><select id="ml" name="language">${langOpts}</select></div>
      <div class="field" style="align-content:end"><button class="btn primary small" type="submit">${icon('plus')} ${t('add')}</button></div></form></div>
    <div class="card"><div class="card-head"><h3>${t('entitlement_title')}</h3></div><p class="hint" style="margin-bottom:.8rem">${t('entitlement_hint')}</p>
      <form class="form" data-form="entitlements"><div class="ent-grid">${ent}</div><div class="actions"><button class="btn primary small" type="submit">${t('save')}</button></div></form></div>
    <div class="card"><div class="card-head"><h3>${t('activity')}</h3></div><ul class="feed">${feed}</ul></div>${demo}
    <div class="actions"><button class="btn quiet" data-action="switch-hh">${icon('logout')} ${t('switch_hh')}</button></div>`;
}

export function help() {
  const faqs = [['faq_onorc', 'what is onorc'], ['faq_collect', 'how to collect ration'], ['faq_rights', 'what is our monthly quota'], ['faq_refused', 'what should i do']]
    .map(([k, say]) => `<button data-action="ask" data-say="${esc(say)}" data-label="${esc(t(k))}">${esc(t(k))}${icon('volume')}</button>`).join('');
  return `<div class="card help-hero"><h2>${t('help_title')}</h2><p style="margin-top:.4rem">${t('helpline')} · 1967</p>
      <div class="help-actions"><a class="btn primary" href="tel:1967">${icon('phone')} ${t('call')}</a><a class="btn" href="tel:14457">${icon('phone')} ${t('ivrs')} 14457</a>
      <a class="btn" href="https://wa.me/919868200445" target="_blank" rel="noopener">${icon('whatsapp')} ${t('whatsapp')}</a></div></div>
    <div class="card"><div class="card-head"><h3>${t('ask_title')}</h3></div><div class="faq">${faqs}</div></div>
    <div class="card"><div class="card-head"><h3>${t('grievance_title')}</h3></div><p class="hint" style="margin-bottom:.8rem">${t('grievance_hint')}</p>
      <button class="btn primary" data-action="grievance" data-cat="other">${icon('shield')} ${t('prepare_complaint')}</button></div>
    <div class="trust">${icon('info')}<p>${t('help_note')} ${t('trust_line')}</p></div>`;
}

const CMD_CARDS = {
  add_member: ['ct_add_member', 'cb_add_member', 'plus'], call: ['ct_call', 'cb_call', 'phone'], whatsapp: ['ct_whatsapp', 'cb_whatsapp', 'whatsapp'],
  entitlement: ['ct_entitlement', 'cb_entitlement', 'check'], reset: ['ct_reset', 'cb_reset', 'undo'],
};

export function pending(d, kind, loc) {
  if (CMD_CARDS[kind]) {
    const [title, button, ic] = CMD_CARDS[kind];
    const who = kind === 'add_member' && d.person
      ? `<dl class="meta"><div><dt>${t('name')}</dt><dd>${esc(d.person.name)}</dd></div><div><dt>${t('place')}</dt><dd>${esc(d.person.location)}</dd></div></dl>` : '';
    return `<div class="pending-head"><span class="pending-icon">${icon(ic)}</span><div><strong>${esc(t(title))}</strong><small>${t('confirm_sub')}</small></div></div>
    <p class="cmd-summary">${esc(d.summary || '')}</p>${who}
    <div class="actions"><button class="btn primary" data-action="confirm">${icon(ic)} ${esc(t(button))}</button><button class="btn quiet" data-action="cancel">${t('cancel_btn')}</button></div>
    <p class="hint">${t('say_yes_no')}</p>`;
  }
  const title = { collection: t('confirm_title'), undo: t('undo_title'), correction: t('fix_title') }[kind] || t('confirm_title');
  const yes = { collection: t('confirm_btn'), undo: t('remove_btn'), correction: t('change_btn') }[kind];
  const warn = (d.warnings || []).map((w) => `<div class="warnbox">${icon('alert')}<span>${w.id === 'over' ? t('ins_over', { grain: esc(grainTitle(w.commodity)), over: fmt(w.over) }) : t('warn_dup')}</span></div>`).join('');
  const rows = d.items.map((i) => `<li><b>${fmt(i.quantity)}</b><span>${t('kg')} · ${esc(grainTitle(i.commodity))}</span><em>${esc(grainName(i.commodity, 'en') === grainName(i.commodity) ? '' : grainName(i.commodity, 'en'))}</em></li>`).join('');
  return `<div class="pending-head"><span class="pending-icon">${icon('check')}</span><div><strong>${esc(title)}</strong><small>${t('confirm_sub')}</small></div></div>
    <ul class="items">${rows}</ul>
    <dl class="meta"><div><dt>${t('location')}</dt><dd>${esc(d.location)}</dd></div><div><dt>${t('member')}</dt><dd>${esc(d.member_name)}</dd></div><div><dt>${t('date_label')}</dt><dd>${esc(fmtDate(d.transaction_date))}</dd></div></dl>
    ${warn}<div class="actions"><button class="btn primary" data-action="confirm">${icon('check')} ${esc(yes)}</button><button class="btn quiet" data-action="cancel">${t('cancel_btn')}</button></div>
    <p class="hint">${t('say_yes_no')}</p>`;
}
