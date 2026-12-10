const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const f2 = (x) => (x == null ? '–' : Number(x).toFixed(2));
const ROLE_COLOR = { input: '#868e96', summarizer: '#1098ad', tools: '#7048e8', predictor: '#3b5bdb', critic: '#f08c00', refiner: '#d9480f', debator: '#d6336c', aggregator: '#2b8a3e' };
const ROLE_ORDER = ['summarizer', 'predictor', 'critic', 'refiner', 'debator', 'aggregator'];
const roleOf = (id) => { const m = /^(summarizer|feedback_tools|predictor|critic|refiner|debator|aggregator|input)/.exec(id); return m ? (m[1] === 'feedback_tools' ? 'tools' : m[1]) : id; };

const UI = JSON.parse(localStorage.getItem('mass-ui') || '{}');            // UI choices survive a reload / server restart
const saveUI = () => localStorage.setItem('mass-ui', JSON.stringify({ mode, tab: UI.tab, D, detailId }));
let S = null, mode = UI.mode || 'mock', busy = false, detailId = UI.detailId || null, D = UI.D || { summarize: 0, tools: 0, reflect: 0, debate: 0, width: 1 }, P = null;
const live = { s1: [], s2: [], s3: [] };

/* ---------------- plumbing ---------------- */
async function load() { S = await (await fetch('/api/state?mode=' + mode)).json(); saveUI(); render(); }
async function post(url, body, onEvent) {
  const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode, ...body }) });
  const rd = res.body.getReader(), dec = new TextDecoder(); let buf = '', out = {};
  for (;;) {
    const { done, value } = await rd.read(); if (done) break;
    buf += dec.decode(value, { stream: true });
    const lines = buf.split('\n'); buf = lines.pop();
    for (const l of lines) if (l.trim()) { const ev = JSON.parse(l); if (ev.type === 'result') out.result = ev; if (ev.type === 'error') out.error = ev.message; onEvent(ev); }
  }
  return out;
}
async function step(key, url, body) {
  busy = true; live[key] = [{ type: 'start' }]; render();
  try { const r = await post(url, body, (ev) => { if (ev.type === 'call') { live[key].push(ev); renderLive(key); } }); live[key] = r.error ? [{ type: 'error', message: r.error }] : []; }
  catch (e) { live[key] = [{ type: 'error', message: String(e) }]; }
  busy = false; await load();
}
function liveHTML(key) {
  const ev = live[key]; if (!ev.length) return '';
  const err = ev.find((e) => e.type === 'error'); if (err) return `<div class="live"><span class="err">✗ ${esc(err.message)}</span></div>`;
  const calls = ev.filter((e) => e.type === 'call');
  return `<div class="live"><div><span class="spin"></span><b>Running…</b> ${calls.filter((c) => c.kind === 'llm').length} LLM request(s) done</div>` +
    calls.map((c) => `<div>${c.kind === 'tool' ? '⚙ tool (no request)' : '#' + c.n + ' ' + esc(c.who)}: <span class="muted">${esc(c.text.replace(/\s+/g, ' ').slice(0, 110))}</span></div>`).join('') + '</div>';
}
function renderLive(key) { const el = $('#' + { s1: 's1-live', s2: 's2-live', s3: 's3-live' }[key]); if (el) el.innerHTML = liveHTML(key); }

/* ---------------- shared pieces ---------------- */
function diff(parent, cand) {
  if (cand === parent) return `<pre>${esc(cand)}</pre><div class="muted">(unchanged)</div>`;
  if (cand.startsWith(parent)) return `<pre><span class="old">${esc(parent)}</span><ins>${esc(cand.slice(parent.length))}</ins></pre>`;
  return `<pre><ins>${esc(cand)}</ins></pre><div class="muted">(rewritten from scratch)</div>`;
}
function judgeHTML(j) {
  const chips = S.scenario.themes.map((t, i) => `<span class="chip ${j.covered[i] ? 'yes' : 'no'}" title="${esc(t)}">${j.covered[i] ? '✓' : '✗'} ${esc(t.length > 46 ? t.slice(0, 44) + '…' : t)}</span>`).join('');
  const c = j.covered.reduce((a, b) => a + b, 0);
  return `${chips}<div class="muted" style="margin-top:4px">coverage ${c}/${j.covered.length} · prioritization ${f2(j.prioritized)} · specificity ${f2(j.specific)}
    → score = 0.6·${f2(c / j.covered.length)} + 0.2·${f2(j.prioritized)} + 0.2·${f2(j.specific)} = <b>${f2(j.score)}</b>${j.error ? ' <span class="err">' + j.error + '</span>' : ''}</div>`;
}
const brief = (b, open) => `<details ${open ? 'open' : ''}><summary class="muted">Brief produced</summary><pre>${esc(b)}</pre></details>`;
function drawGraph(g, mark) {
  const nw = g.node_w, nh = g.node_h, N = Object.fromEntries(g.nodes.map((n) => [n.id, n]));
  let s = `<svg width="${g.width}" height="${g.height}" viewBox="0 0 ${g.width} ${g.height}"><defs><marker id="ar" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0L8,4L0,8z" fill="#868e96"/></marker></defs>`;
  g.groups.forEach((b) => { s += `<rect x="${b.x}" y="${b.y}" width="${b.w}" height="${b.h}" rx="10" fill="none" stroke="#adb5bd" stroke-dasharray="5 4"/><text x="${b.x + 8}" y="${b.y + 14}" font-size="11" fill="#868e96">${esc(b.label)}</text>`; });
  g.edges.forEach((e) => {
    const a = N[e.from], b = N[e.to], x1 = a.x + nw / 2, x2 = b.x - nw / 2, mx = (x1 + x2) / 2;
    s += `<path d="M${x1},${a.y} C${mx},${a.y} ${mx},${b.y} ${x2 - 2},${b.y}" fill="none" stroke="${e.kind === 'cross' ? '#d6336c' : '#868e96'}" stroke-width="1.3" ${e.kind === 'cross' ? 'stroke-dasharray="4 3"' : ''} marker-end="url(#ar)"/>`;
  });
  g.nodes.forEach((n) => {
    const r = roleOf(n.id), tun = mark && r !== 'tools' && r !== 'input';
    s += `<g><rect x="${n.x - nw / 2}" y="${n.y - nh / 2}" width="${nw}" height="${nh}" rx="8" fill="${ROLE_COLOR[r] || '#495057'}" ${tun ? 'stroke="#fab005" stroke-width="3"' : ''}/>
      <text x="${n.x}" y="${n.y - 3}" text-anchor="middle" font-size="12.5" font-weight="700" fill="#fff">${esc(n.label)}</text>
      <text x="${n.x}" y="${n.y + 12}" text-anchor="middle" font-size="10" fill="#ffffffcc">${esc(n.role)}</text>${tun ? `<text x="${n.x + nw / 2 - 6}" y="${n.y - nh / 2 + 4}" text-anchor="end" font-size="13">✎</text>` : ''}</g>`;
  });
  return s + '</svg>';
}
const step_ = (n, title, body, cls = '') => `<div class="step ${cls}"><div class="n">${n}</div><div class="b"><div class="t">${title}</div>${body}</div></div>`;

/* ---------------- render ---------------- */
function render() {
  const ok = S.mode === 'mock' || S.has_key;
  $('#budget').className = 'badge' + (ok ? '' : ' warn');
  $('#budget').textContent = S.mode === 'mock' ? 'Mock · requests are simulated' : !S.has_key ? 'No API key in .env' :
    `${S.provider} · ${S.model} · today ${S.used_today}${S.daily_limit ? ' / ' + S.daily_limit : ''} requests`;
  $('#scn-title').textContent = S.scenario.title; $('#scn-fb').textContent = S.scenario.feedback;
  $('#scn-themes').innerHTML = S.scenario.themes.map((t) => `<li>${esc(t)}</li>`).join('');
  render1(); render2(); render3();
}

/* ---- stage 1 ---- */
function render1() {
  const s1 = S.state.s1, k = s1.rounds.length, max = S.max_s1_rounds, done = k > max, cost = k === 0 ? 2 : 3;
  const b = $('#s1-run');
  b.disabled = busy || done || (S.mode === 'live' && !S.has_key);
  b.textContent = done ? 'Stage 1 finished' : k === 0 ? '▶ Evaluate the default prompt (2 requests)' : `▶ Round ${k} of ${max}: improve the prompt (3 requests)`;
  $('#s1-note').textContent = done ? 'Reset to redo.' : k === 0 ? 'Baseline: run the Predictor once with its default prompt, then judge it.' : 'Propose → run → judge → accept/reject.';
  $('#s1-live').innerHTML = liveHTML('s1');
  $('#s1-rounds').innerHTML = s1.rounds.map(round1).join('') || '<div class="muted">No rounds yet. Press the button to start.</div>';
  const best = s1.best;
  $('#s1-store').innerHTML = `<h3>Saved prompt store</h3><div class="muted">File: <code>${esc(S.state_file)}</code> → <code>prompts.predictor</code><br>Stage 2 and 3 read the prompt saved here.</div>` +
    (s1.versions.length ? s1.versions.map((v) => `<div class="ver ${best && v.round === best.round ? 'hl' : ''}"><b>v${v.v}</b> · round ${v.round} · score ${f2(v.score)}
      <span class="tag ${v.v === 0 ? 'base' : v.accepted ? 'ok' : 'bad'}">${v.v === 0 ? 'baseline' : v.accepted ? 'saved' : 'rejected'}</span></div>`).join('') : '<div class="muted" style="margin:8px 0">Nothing saved yet (default prompt in use).</div>') +
    `<h4 style="margin-top:12px">Prompt currently in use</h4><pre>${esc(S.state.prompts.predictor)}</pre>`;
}
function round1(r) {
  const base = r.kind === 'baseline', v = S.state.s1.versions.find((x) => x.round === r.round);
  const decision = base ? `Baseline score <b>${f2(r.score)}</b> → saved as <b>v0</b> (the bar to beat).`
    : r.accepted ? `Score ${f2(r.score)} &gt; best ${f2(r.prev_best)} → <b style="color:var(--ok)">ACCEPT</b>, saved as <b>v${v.v}</b>. It is now the prompt in use.`
      : `Score ${f2(r.score)} ≤ best ${f2(r.prev_best)} → <b style="color:var(--bad)">REJECT</b>. The previous best prompt stays saved.`;
  let n = 1, h = '';
  if (!base) h += step_(n++, 'Proposer call <small>1 request · asks the LLM to rewrite the prompt, given the current prompt + the last metric</small>', diff(r.parent_prompt, r.prompt));
  h += step_(n++, `Predictor call <small>1 request · runs the agent with ${base ? 'the default' : 'the proposed'} prompt</small>`, brief(r.brief));
  h += step_(n++, 'Judge call <small>1 request · scores the brief against the gold issues</small>', judgeHTML(r.judge));
  h += step_(n, 'Check', `<div>${decision}</div>`, 'check');
  return `<div class="round ${base ? '' : r.accepted ? 'acc' : 'rej'}"><div class="rh">Round ${r.round} · ${base ? 'baseline' : 'proposal'}<span class="muted">score ${f2(r.score)}</span>
    <span class="tag ${base ? 'base' : r.accepted ? 'ok' : 'bad'}">${base ? 'BASELINE' : r.accepted ? 'ACCEPTED' : 'REJECTED'}</span></div>${h}</div>`;
}

/* ---- stage 2 ---- */
const BLOCKS = [['summarize', 'Summarizer', 'merge duplicate signals first'], ['tools', 'Tools', 'Python tagger, no LLM request'], ['width', '3 parallel Predictors + Aggregator', 'independent drafts, merged'],
  ['reflect', 'Reflect', 'critic → refiner per draft'], ['debate', 'Debate', 'agents read each other (needs 3 predictors)']];
function renderChips() {
  $('#chips').innerHTML = BLOCKS.map(([k, t, d]) => {
    const on = k === 'width' ? D.width > 1 || D.debate : D[k], off = k === 'width' && D.debate;
    return `<div class="cb ${on ? 'on' : ''} ${off ? 'off' : ''}" data-k="${k}"><b>${on ? '☑' : '☐'} ${t}</b><small>${d}</small></div>`;
  }).join('');
  document.querySelectorAll('.cb').forEach((el) => el.onclick = () => {
    const k = el.dataset.k; if (el.classList.contains('off') || busy) return;
    if (k === 'width') D.width = D.width > 1 ? 1 : 3; else D[k] = D[k] ? 0 : 1;
    if (k === 'debate' && D.debate) D.width = 3;
    updatePreview();
  });
}
const PRESETS = { single: { summarize: 0, tools: 0, reflect: 0, debate: 0, width: 1 }, tools: { summarize: 0, tools: 1, reflect: 0, debate: 0, width: 1 }, par: { summarize: 0, tools: 0, reflect: 0, debate: 0, width: 3 },
  best: { summarize: 1, tools: 1, reflect: 1, debate: 0, width: 1 }, big: { summarize: 1, tools: 1, reflect: 1, debate: 1, width: 3 } };
document.querySelectorAll('[data-p]').forEach((b) => b.onclick = () => { D = { ...PRESETS[b.dataset.p] }; updatePreview(); });
async function updatePreview() {
  saveUI(); renderChips();
  P = await (await fetch('/api/stage2/preview', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode, ...D }) })).json();
  renderPreview();
}
function promptTag(role) {
  const p = S.state.prompts[role], d = S.defaults[role];
  return p === d ? '<span class="muted">default prompt</span>' : '<span class="tag ok">tuned (stage 1)</span>';
}
function renderPreview() {
  if (!P) return;
  const exists = S.state.s2.candidates.some((c) => c.id === P.id), ok = S.mode === 'mock' || S.has_key;
  $('#pv-meta').innerHTML = `<b>${esc(P.label)}</b> · ${P.n_agents} agents (${P.n_llm} LLM) → <b>${P.requests} requests</b> (${P.n_llm} agent + 1 judge)`;
  $('#pv-graph').innerHTML = drawGraph(P.graph, false);
  $('#pv-agents').innerHTML = `<table><tr><th>Agent</th><th>Role</th><th>Receives from</th><th>Prompt</th></tr>` + P.agents.map((a) =>
    `<tr><td>${esc(a.label)}</td><td>${a.role}</td><td>${[...new Set(a.from)].join(', ')}</td><td>${a.role === 'tools' ? '<span class="muted">python, no prompt</span>' : promptTag(a.role)}</td></tr>`).join('') + '</table>';
  const b = $('#s2-run'); b.disabled = busy || exists || !ok;
  b.textContent = exists ? 'Already evaluated' : `▶ Run & judge this workflow (${P.requests} requests)`;
  $('#s2-note').textContent = exists ? 'See the table on the right.' : '';
}
function render2() {
  $('#s2-live').innerHTML = liveHTML('s2'); renderChips(); renderPreview();
  const cs = S.state.s2.candidates, sel = S.state.s2.selected, base = cs.find((c) => c.id === 's0t0r0d0w1');
  $('#cands').innerHTML = cs.length ? `<tr><th>Topology</th><th>Agents</th><th>Req.</th><th>Score</th><th title="score ÷ single-predictor score (paper's incremental influence)">Influence</th><th></th></tr>` +
    cs.map((c) => `<tr class="click ${c.id === sel ? 'sel' : ''}" data-id="${c.id}"><td>${c.id === sel ? '★ ' : ''}${esc(c.label)}</td><td>${c.n_agents}</td><td>${c.requests}</td>
      <td>${f2(c.score)} <span class="bar" style="width:${c.score * 60}px"></span></td><td>${base ? f2(c.score / base.score) + '×' : '–'}</td><td>${c.id === sel ? '' : '<button class="small" data-sel="' + c.id + '">Select</button>'}</td></tr>`).join('')
    : '<tr><td class="muted">Nothing evaluated yet. Design a workflow on the left and run it.</td></tr>';
  $('#cand-note').textContent = cs.length ? 'Tip: start with the single predictor as the reference; the winner is the best score, ties → fewer agents. Click a row to inspect.' : '';
  document.querySelectorAll('#cands tr.click').forEach((tr) => tr.onclick = (e) => { if (e.target.dataset.sel) return; detailId = tr.dataset.id; saveUI(); render2(); });
  document.querySelectorAll('[data-sel]').forEach((b) => b.onclick = async () => { await fetch('/api/stage2/select', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode, id: b.dataset.sel }) }); detailId = b.dataset.sel; await load(); });
  const c = cs.find((x) => x.id === (detailId || sel)) || cs[cs.length - 1];
  $('#s2-detail').innerHTML = !c ? '<h3>Workflow after design</h3><div class="muted">The designed workflow and its result appear here.</div>' :
    `<h3>${c.id === sel ? '★ Selected workflow' : 'Workflow'}: ${esc(c.label)}</h3><div class="graph">${drawGraph(c.graph, false)}</div>${judgeHTML(c.judge)}${brief(c.brief)}
     <div class="actions">${c.id === sel ? '<span class="tag ok">Selected → used in stage 3</span>' : `<button class="primary" id="sel-btn">Select this workflow for stage 3</button>`}</div>`;
  const sb = $('#sel-btn'); if (sb) sb.onclick = async () => { await fetch('/api/stage2/select', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode, id: c.id }) }); await load(); };
}

/* ---- stage 3 ---- */
function interplay(graph, role) {
  const ids = Object.fromEntries(graph.nodes.map((n) => [n.id, roleOf(n.id)])), me = Object.keys(ids).filter((i) => ids[i] === role);
  const pre = [...new Set(graph.edges.filter((e) => me.includes(e.to)).map((e) => ids[e.from]))], post = [...new Set(graph.edges.filter((e) => me.includes(e.from)).map((e) => ids[e.to]))];
  return `${pre.join(', ') || '–'} → <b>${role}</b>${me.length > 1 ? ' ×' + me.length : ''} → ${post.join(', ') || 'final brief'}`;
}
function render3() {
  const s3 = S.state.s3, el = $('#s3-body');
  if (!s3) { el.innerHTML = '<div class="card">No workflow selected yet. Go to stage 2, evaluate some topologies and press <b>Select</b>.</div>'; return; }
  const cfg = s3.cfg, cand = S.state.s2.candidates.find((c) => c.id === s3.id), roles = ROLE_ORDER.filter((r) => ({ summarizer: cfg.summarize, predictor: 1, critic: cfg.reflect, refiner: cfg.reflect, debator: cfg.debate, aggregator: cfg.debate || cfg.aggregate > 1 })[r]);
  const nllm = cand.n_llm, ok = S.mode === 'mock' || S.has_key;
  const rows = roles.map((r) => {
    const tried = s3.rounds.filter((x) => x.role === r), acc = tried.filter((x) => x.accepted).length, p = s3.prompts[r], d = S.defaults[r];
    const tag = acc ? `<span class="tag ok">tuned in stage 3 ×${acc}</span>` : p !== d ? '<span class="tag ok">from stage 1</span>' : '<span class="muted">default</span>';
    return `<tr><td><b>${r}</b></td><td>${interplay(cand.graph, r)}</td><td>${tag}<pre>${esc(p.length > 220 ? p.slice(0, 220) + '…' : p)}</pre></td><td>${nllm + 2}</td>
      <td><button class="small" data-r="${r}" ${busy || !ok ? 'disabled' : ''}>Optimize${tried.length ? ' again' : ''}</button></td></tr>`;
  }).join('');
  const delta = s3.score - s3.base_score;
  el.innerHTML = `<div class="card"><h3>Selected workflow: ${esc(s3.label)}</h3><div class="graph">${drawGraph(cand.graph, true)}</div>
    <div class="muted">✎ = optimization point (an LLM agent whose prompt can be tuned in the context of the whole workflow). Tools are plain Python: nothing to tune.</div>
    <div style="margin-top:8px">Workflow score: <b>${f2(s3.base_score)}</b> (stage 2) → <b>${f2(s3.score)}</b> now <span class="${delta > 0 ? '' : 'muted'}" style="color:${delta > 0 ? 'var(--ok)' : ''}">${delta > 0 ? '+' + f2(delta) : 'no change'}</span>
    <button class="link" id="s3-reset">Reset stage 3</button></div></div>
    <div class="card"><h3>Optimization points</h3><table><tr><th>Agent role</th><th>Interplay in this workflow</th><th>Current prompt</th><th>Req.</th><th></th></tr>${rows}</table>
    <div class="muted">One click = propose (1) + run the whole workflow (${nllm}) + judge (1) = ${nllm + 2} requests. Kept only if the whole workflow's score goes up.</div></div>
    <div id="s3-live">${liveHTML('s3')}</div>${s3.rounds.map(round3).join('')}
    <div class="card"><h3>Final workflow output</h3>${judgeHTML(s3.judge)}${brief(s3.brief, true)}</div>`;
  el.querySelectorAll('[data-r]').forEach((b) => b.onclick = () => step('s3', '/api/stage3/step', { role: b.dataset.r }));
  $('#s3-reset').onclick = async () => { await fetch('/api/reset', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode, stage: 3 }) }); load(); };
}
function round3(r, i) {
  let h = step_(1, `Proposer call <small>1 request · prompt for <b>${r.role}</b>, told about its neighbours in the workflow</small>`, `<div class="muted">${esc(r.context)}</div>` + diff(r.parent_prompt, r.prompt));
  h += step_(2, `Whole-workflow run <small>${S.state.s3 ? '' : ''}every agent runs with the new ${r.role} prompt</small>`, brief(r.brief));
  h += step_(3, 'Judge call <small>1 request</small>', judgeHTML(r.judge));
  h += step_(4, 'Check', r.accepted ? `Workflow score ${f2(r.score)} &gt; ${f2(r.before)} → <b style="color:var(--ok)">ACCEPT</b>, ${r.role} prompt saved.` : `Workflow score ${f2(r.score)} ≤ ${f2(r.before)} → <b style="color:var(--bad)">REJECT</b>, old ${r.role} prompt kept.`, 'check');
  return `<div class="round ${r.accepted ? 'acc' : 'rej'}"><div class="rh">Optimization ${i + 1} · ${r.role}<span class="muted">${f2(r.before)} → ${f2(r.score)}</span><span class="tag ${r.accepted ? 'ok' : 'bad'}">${r.accepted ? 'ACCEPTED' : 'REJECTED'}</span></div>${h}</div>`;
}

/* ---------------- wiring ---------------- */
document.querySelectorAll('#tabs button').forEach((b) => b.onclick = () => {
  UI.tab = b.dataset.t; saveUI();
  document.querySelectorAll('#tabs button').forEach((x) => x.classList.toggle('on', x === b));
  document.querySelectorAll('.tab').forEach((t) => t.classList.toggle('on', t.id === 't' + b.dataset.t));
});
$('#mode').value = mode;
$('#mode').onchange = () => { mode = $('#mode').value; detailId = null; load().then(updatePreview); };
$('#s1-run').onclick = () => step('s1', '/api/stage1/step', {});
$('#s2-run').onclick = () => step('s2', '/api/stage2/run', D);
$('#s1-reset').onclick = async () => { await fetch('/api/reset', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode, stage: 1 }) }); detailId = null; await load(); updatePreview(); };
load().then(updatePreview);
const _t = new URLSearchParams(location.search).get('tab') || UI.tab; if (_t) document.querySelector('#tabs button[data-t="' + _t + '"]').click();
