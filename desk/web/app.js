'use strict';
// All outside text is placed with textContent (never as HTML), and only http(s) links become links.
const PAGES = [['home', 'Home'], ['news', 'News'], ['strategy', 'Strategy'], ['stocks', 'Stocks'], ['files', 'Company files'],
  ['findings', 'Findings'], ['plans', 'Trade plans'], ['live', 'Live watch'], ['predictions', 'Predictions'],
  ['lessons', 'Lessons'], ['gems', 'Gems'], ['filings', 'Results & filings'], ['data', 'Data'], ['runs', 'Runs'],
  ['changes', 'Changes']];

function el(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) node.setAttribute(k, v === true ? '' : v);
  }
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false) node.append(kid);
  return node;
}
const link = (url, text) => /^https?:\/\//.test(url || '') ? el('a', { href: url, target: '_blank', rel: 'noopener noreferrer' }, text || 'source') : el('span', {}, text || '');
const when = (t) => t ? new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false }).format(t * 1000) : '—';
const num = (v, d = 2) => v === null || v === undefined ? '—' : Number(v).toLocaleString('en-IN', { maximumFractionDigits: d });
const pct = (v) => v === null || v === undefined ? el('span', { class: 'muted' }, '—') : el('span', { class: v >= 0 ? 'up' : 'down' }, (v >= 0 ? '+' : '') + Number(v).toFixed(2) + '%');
const muted = (...t) => el('div', { class: 'muted' }, ...t);
const empty = (t) => el('div', { class: 'card muted' }, t);
const h2 = (t) => el('h2', {}, t);
const card = (...kids) => el('div', { class: 'card' }, ...kids);
const stockLink = (s) => el('a', { href: '#stock/' + encodeURIComponent(s) }, s);

function table(heads, rows, none = 'Nothing yet.') {
  if (!rows.length) return empty(none);
  return el('div', { class: 'scroll' }, el('table', {},
    el('tr', {}, heads.map((h) => el('th', { class: h.startsWith('>') ? 'r' : null }, h.replace(/^>/, '')))),
    rows.map((r) => el('tr', {}, r.map((c, i) => el('td', { class: heads[i].startsWith('>') ? 'r' : null }, c ?? '—'))))));
}

async function post(body) {
  const res = await fetch('/api/action', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Desk': '1' }, body: JSON.stringify(body) });
  const out = await res.json();
  if (!out.ok) alert(out.error || 'That did not work.');
  else if (out.count) alert(out.count + ' holdings imported.');
  draw(true);
}
const button = (text, body) => el('button', { onclick: () => post(body) }, text);

function reportCard(r) {
  let group = null;
  const items = [];
  for (const i of r.items) {
    if (i.h !== group) { group = i.h; items.push(el('h2', {}, group)); }
    items.push(el('div', { class: 'item' }, i.t, ' ', i.url ? link(i.url, i.source || 'source') : muted(i.source || '')));
  }
  return card(el('b', {}, r.headline), muted(r.job + ' · ' + when(r.ts)), r.alert ? el('div', { class: 'warn' }, '⚠ ' + r.alert) : null, items);
}
const findingItem = (f) => el('div', { class: 'item' }, el('b', {}, f.symbol ? stockLink(f.symbol) : '', ' ', f.headline),
  f.detail ? el('div', {}, f.detail) : null, muted(f.kind.replace('_', ' ') + ' · ' + when(f.ts) + ' · '), f.url ? link(f.url, f.source) : muted(f.source));
const filingRow = (f) => [when(f.published), f.symbol ? stockLink(f.symbol) : f.company, f.category, f.url ? link(f.url, f.title || 'open') : f.title];
const alertRows = (alerts) => table(['When', 'Stock', 'Alert'], alerts.map((a) => [when(a.ts), a.symbol ? stockLink(a.symbol) : '', a.message]), 'No alerts yet.');
const usageText = (u) => 'Claude usage: 5-hour ' + (u.five_hour === undefined ? '—' : Math.round(u.five_hour * 100) + '%') + ' · 7-day ' + (u.seven_day === undefined ? '—' : Math.round(u.seven_day * 100) + '%');
const priceCards = (quotes) => el('div', { class: 'grid' }, quotes.filter((q) => q.price !== undefined).map((q) =>
  card(muted(q.name), el('div', { class: 'num' }, num(q.price)), pct(q.change_pct), muted(when(q.asof)))));

const views = {
  home: (d) => [
    muted(usageText(d.usage)),
    d.pending ? card(el('a', { href: '#changes' }, d.pending + ' instruction change(s) waiting for your decision')) : null,
    d.feeds.some((f) => f.stale) ? el('div', { class: 'warn' }, 'Stale feeds: ' + d.feeds.filter((f) => f.stale).map((f) => f.name).join(', ')) : muted('All feeds are fresh.'),
    h2('Prices'), priceCards(d.quotes.slice(0, 9)),
    h2('Run a job now'), el('div', { class: 'row' }, ['morning', 'hourly', 'close', 'gold', 'review'].map((j) => button(j, { type: 'run_job', job: j }))),
    h2('Latest reports'), d.reports.length ? el('div', { class: 'cols' }, d.reports.map(reportCard)) : empty('No Claude run has finished yet.'),
    h2('Alerts'), alertRows(d.alerts),
  ],
  news: (d) => {
    const rows = (list) => list.map((n) => [when(n.published), n.symbols ? stockLink(n.symbols.split(',')[0]) : '', link(n.url, n.title), n.source]);
    return [h2('Big market events'), alertRows(d.alerts),
      h2('Your stocks'), table(['When', 'Stock', 'Headline', 'Source'], rows(d.mine), 'No company headlines yet.'),
      h2('Market'), table(['When', 'Stock', 'Headline', 'Source'], rows(d.market))];
  },
  strategy: (d) => {
    const input = el('input', { size: 70, placeholder: 'Add your own rule…' });
    return [muted('Rules the runs are told to follow. The nightly review adds and retires them; you have the last word.'),
      el('div', { class: 'row' }, input, el('button', { onclick: () => post({ type: 'playbook_add', text: input.value }) }, 'Add')),
      table(['Rule', 'Why', 'Added', ''], d.playbook.map((p) => [el('span', { class: p.active ? null : 'muted' }, p.text), p.why, when(p.ts),
        button(p.active ? 'Retire' : 'Restore', { type: 'playbook_toggle', id: p.id })]), 'No rules yet. The first nightly review will start the list.')];
  },
  stocks: (d) => {
    const symbol = el('input', { placeholder: 'NSE symbol' }), name = el('input', { placeholder: 'Company name' });
    const csv = el('textarea', { placeholder: 'Paste your holdings CSV here (needs symbol, quantity and average price columns)' });
    return [table(['Symbol', 'Company', '>Price', '>Change', '>Qty', '>Avg', '>Profit/loss', 'Updated'], d.stocks.map((s) => [stockLink(s.symbol), s.name, num(s.price), pct(s.change_pct),
      num(s.qty, 0), num(s.avg_price), s.pnl === null ? '—' : el('span', { class: s.pnl >= 0 ? 'up' : 'down' }, num(s.pnl)), when(s.asof)])),
      h2('Add a stock'), el('div', { class: 'row' }, symbol, name, el('button', { onclick: () => post({ type: 'stock_add', symbol: symbol.value, name: name.value }) }, 'Add')),
      h2('Import holdings'), csv, el('div', { class: 'row' }, el('button', { onclick: () => post({ type: 'holdings_import', csv: csv.value }) }, 'Import'))];
  },
  files: (d) => [muted('One running file per company: notes, results, filings, news, plans and predictions.'),
    el('div', { class: 'grid' }, d.stocks.map((s) => card(el('b', {}, stockLink(s.symbol)), muted(s.name), muted(s.notes + ' notes · ' + s.findings + ' findings · ' + s.filings + ' filings'))))],
  stock: (d) => {
    const note = el('input', { size: 70, placeholder: 'Add your own note…' });
    const s = d.stock;
    return [muted(s.name), el('div', { class: 'num' }, num(s.price), ' ', pct(s.change_pct)),
      el('div', { class: 'row' }, note, el('button', { onclick: () => post({ type: 'note_add', symbol: s.symbol, text: note.value }) }, 'Add note')),
      h2('Notes and findings'), d.findings.length ? card(d.findings.map(findingItem)) : empty('Nothing yet.'),
      h2('Filings'), table(['When', 'Stock', 'Type', 'Filing'], d.filings.map(filingRow), 'No filings seen since the desk started.'),
      h2('News'), table(['When', 'Headline', 'Source'], d.news.map((n) => [when(n.published), link(n.url, n.title), n.source])),
      h2('Trade plans'), table(['Status', 'Side', '>Entry', '>Stop', '>Target', 'Reason'], d.plans.map((p) => [p.status, p.direction, num(p.entry), num(p.stop), num(p.target), p.reason])),
      h2('Predictions'), table(['Call', 'Due', '>Confidence', 'Status'], d.predictions.map((p) => [p.op + ' ' + num(p.level), p.due, Math.round(p.confidence * 100) + '%', p.status])),
      h2('Daily closes'), table(['Date', '>Close', '>Volume'], d.daily.slice(0, 30).map((r) => [r.date, num(r.close), num(r.volume, 0)]))];
  },
  findings: (d) => [h2('Findings'), d.findings.length ? card(d.findings.map(findingItem)) : empty('Findings appear after the first Claude run.'),
    h2('Reports'), d.reports.length ? el('div', { class: 'cols' }, d.reports.map(reportCard)) : empty('No reports yet.')],
  plans: (d) => {
    const f = { symbol: el('input', { placeholder: 'Symbol', size: 12 }), direction: el('select', {}, el('option', {}, 'long'), el('option', {}, 'short')),
      entry: el('input', { placeholder: 'Entry', size: 8 }), stop: el('input', { placeholder: 'Stop', size: 8 }), target: el('input', { placeholder: 'Target', size: 8 }), reason: el('input', { placeholder: 'Why', size: 36 }) };
    return [muted('Ideas only. Nothing here places an order. Activate a plan to get alerts at its levels.'),
      table(['Status', 'Stock', 'Side', '>Entry', '>Stop', '>Target', '>Now', 'Reason', ''], d.plans.map((p) => [p.status + (p.result_pct !== null ? ' ' + p.result_pct + '%' : ''), stockLink(p.symbol), p.direction,
        num(p.entry), num(p.stop), num(p.target), num(p.now), p.reason,
        el('div', { class: 'row' }, p.status === 'idea' ? button('Activate', { type: 'plan_status', id: p.id, status: 'active' }) : null,
          p.status === 'active' ? button('Close', { type: 'plan_status', id: p.id, status: 'closed' }) : null,
          p.status === 'idea' || p.status === 'active' ? button('Drop', { type: 'plan_status', id: p.id, status: 'dropped' }) : null)])),
      h2('Add your own'), el('div', { class: 'row' }, Object.values(f), el('button', { onclick: () => post({ type: 'plan_add', ...Object.fromEntries(Object.entries(f).map(([k, v]) => [k, v.value])) }) }, 'Add'))];
  },
  live: (d) => [muted('Refreshes every 2 seconds. NSE prices are a few seconds behind; BSE about 15 minutes.'), priceCards(d.quotes),
    h2('Active trade plans'), table(['Stock', 'Side', '>Entry', '>Stop', '>Target'], d.plans.map((p) => [stockLink(p.symbol), p.direction, num(p.entry), num(p.stop), num(p.target)]), 'No active plans.'),
    h2('Alerts'), alertRows(d.alerts)],
  predictions: (d) => [card(el('b', {}, d.stats.scored ? d.stats.right + ' of ' + d.stats.scored + ' right' : 'Nothing has come due yet'),
    d.stats.bands.map((b) => muted('When it said ' + b.claimed + ' it was right ' + b.actual_pct + '% of the time (' + b.count + ')'))),
    table(['Made', 'Stock', 'Call', '>Price then', 'Due', '>Confidence', 'Status', '>Actual', 'Why'], d.predictions.map((p) => [when(p.ts), stockLink(p.symbol), p.op + ' ' + num(p.level), num(p.base), p.due,
      Math.round(p.confidence * 100) + '%', el('span', { class: p.status === 'right' ? 'up' : p.status === 'wrong' ? 'down' : 'muted' }, p.status), num(p.actual), p.reason]))],
  lessons: (d) => [table(['When', 'Area', 'Lesson'], d.lessons.map((l) => [when(l.ts), l.area, l.text]), 'Lessons appear after the first nightly review (21:30).')],
  gems: (d) => [h2('Ideas being followed'), table(['Company', 'Why', 'Stage'], d.gems.map((g) => {
    const stage = el('select', { onchange: (e) => post({ type: 'gem_stage', id: g.id, stage: e.target.value }) }, ['spotted', 'researching', 'watching', 'plan', 'dropped'].map((s) => el('option', { selected: s === g.stage }, s)));
    return [el('div', {}, el('b', {}, g.symbol), muted(g.name)), g.thesis, stage];
  }), 'No gems yet. The close run adds them.'),
    h2('Unusual strength in the latest NSE price file'), muted('Up 4% or more on 4 times the usual volume with 40% or more delivery. A screen, not a recommendation.'),
    table(['Symbol', '>Close', '>Change', '>Volume ×', '>Delivery %'], d.candidates.map((c) => [c.symbol, num(c.close), pct(c.change_pct), c.volume_x, c.delivery_pct]), 'Needs about two weeks of price files.')],
  filings: (d) => [h2('Results'), d.results.length ? card(d.results.map(findingItem)) : empty('Results summaries appear after a close run.'),
    h2(d.all ? 'All NSE filings' : 'Filings on your stocks'), el('div', { class: 'row' }, el('button', { onclick: () => { filingsAll = !filingsAll; draw(true); } }, d.all ? 'Only my stocks' : 'Show the whole market')),
    table(['When', 'Company', 'Type', 'Filing'], d.filings.map(filingRow), 'None since the desk started.')],
  data: (d) => [h2('Download'), el('div', { class: 'row' }, d.tables.map((t) => el('a', { href: '/export/' + t.name + '.csv' }, t.name + ' (' + t.rows + ')'))),
    h2('Economic calendar'), table(['When', 'Country', 'Event', 'Impact', 'Forecast', 'Previous'], d.events.map((e) => [when(e.at), e.country, e.title, e.impact, e.forecast, e.previous])),
    h2('News'), table(['When', 'Headline', 'Source', 'Stocks'], d.news.map((n) => [when(n.published), link(n.url, n.title), n.source, n.symbols])),
    h2('Captured from the browser'), muted('Token for the browser script: ' + d.token),
    d.captured.tables ? d.captured.tables.map((t) => table((t[0] || ['']).map(String), t.slice(1, 30))) : empty('Nothing captured yet.')],
  runs: (d) => [muted(usageText(d.usage)), table(['When', 'Job', 'Status', '>Seconds', 'Model', '>Tokens', 'Note'], d.runs.map((r) => [when(r.started), r.job,
    el('span', { class: r.status === 'ok' ? 'up' : r.status === 'error' ? 'down' : 'muted' }, r.status), r.finished ? Math.round(r.finished - r.started) : '…', r.model, num(r.tokens, 0), r.note]), 'No runs yet.'),
    h2('Feeds'), table(['Feed', 'Last success', 'State'], d.feeds.map((f) => [f.name, when(f.last_ok), el('span', { class: f.stale ? 'down' : 'up' }, f.stale ? (f.error || 'stale') : 'ok')]))],
  changes: (d) => [muted('Changes the nightly review wants to make to how a job works. Nothing marked pending is in use.'),
    table(['When', 'Job', 'Change', 'Why', 'Status', ''], d.changes.map((c) => [when(c.ts), c.job, c.instruction, c.why, c.status,
      el('div', { class: 'row' }, c.status === 'pending' ? [button('Approve', { type: 'change_status', id: c.id, status: 'applied' }), button('Reject', { type: 'change_status', id: c.id, status: 'rejected' })] : null,
        c.status === 'applied' ? button('Undo', { type: 'change_status', id: c.id, status: 'reverted' }) : null)]), 'No proposals yet.')],
};

let filingsAll = false;
let shown = '';
async function draw(force) {
  const [name, arg] = (location.hash.slice(1) || 'home').split('/');
  const view = views[name] ? name : 'home';
  const nav = document.getElementById('nav');
  nav.replaceChildren(el('b', {}, 'Market Desk'), ...PAGES.map(([id, label]) => el('a', { href: '#' + id, class: id === view || (view === 'stock' && id === 'files') ? 'on' : null }, label)));
  // do not wipe a box the user is typing in
  const active = document.activeElement;
  if (!force && active && ['INPUT', 'TEXTAREA', 'SELECT'].includes(active.tagName)) return;
  if (!force && [...document.querySelectorAll('main input, main textarea')].some((i) => i.value)) return;
  const query = view === 'stock' ? '?symbol=' + encodeURIComponent(decodeURIComponent(arg || '')) : view === 'filings' && filingsAll ? '?all=1' : '';
  const main = document.getElementById('main');
  try {
    const res = await fetch('/api/' + view + query);
    if (!res.ok) throw new Error(res.status);
    const data = await res.json();
    const title = view === 'stock' ? decodeURIComponent(arg || '') : PAGES.find((p) => p[0] === view)[1];
    const text = JSON.stringify(data) + view + (arg || '');
    if (!force && text === shown) return;
    shown = text;
    main.replaceChildren(el('h1', {}, title), ...views[view](data).flat().filter(Boolean));
  } catch (error) {
    shown = '';
    main.replaceChildren(empty('Cannot reach the desk service. Is it running? (' + error.message + ')'));
  }
}
addEventListener('hashchange', () => { scrollTo(0, 0); draw(true); });
draw(true);
let tick = 0;
setInterval(() => { tick += 1; if (location.hash.startsWith('#live') || tick % 8 === 0) draw(false); }, 2000);
