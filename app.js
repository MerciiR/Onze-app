'use strict';

/* ---------- Opslag ---------- */
const KEY = 'onze-app-v1';
const COLORS = ['#2f6f5e', '#c0663f', '#5b5fc7', '#b0437a', '#3a8bb5', '#8a7a2a'];
const uid = () => Math.random().toString(36).slice(2, 10);

const emptyState = () => ({
  household: 'Ons huis',
  members: [],
  shop: [],
  tasks: [],
  expenses: [],
  history: [],
});

let state = load();
let tab = 'home';
let shopFilter = 'open';
let taskFilter = 'all';

function load() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY));
    return s ? { ...emptyState(), ...s } : emptyState();
  } catch { return emptyState(); }
}
function save() {
  localStorage.setItem(KEY, JSON.stringify(state));
  render();
}

/* ---------- Hulpjes ---------- */
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const member = (id) => state.members.find((m) => m.id === id);
const nameOf = (id) => member(id)?.name ?? 'Iedereen';
const euro = (cents) => (cents / 100).toLocaleString('nl-NL', { style: 'currency', currency: 'EUR' });
const today = () => new Date().toISOString().slice(0, 10);
const fmtDate = (d) => new Date(d + 'T12:00').toLocaleDateString('nl-NL', { weekday: 'short', day: 'numeric', month: 'short' });

function avatar(id) {
  const m = member(id);
  if (!m) return `<span class="avatar" style="background:var(--muted)" aria-hidden="true">★</span>`;
  return `<span class="avatar" style="background:${m.color}" aria-hidden="true">${esc(m.name.slice(0, 2).toUpperCase())}</span>`;
}
function memberOptions(selected, withAll = false) {
  return (withAll ? `<option value="">Iedereen</option>` : '') +
    state.members.map((m) => `<option value="${m.id}" ${m.id === selected ? 'selected' : ''}>${esc(m.name)}</option>`).join('');
}
function empty(icon, text) {
  return `<div class="empty"><div>${icon}</div>${text}</div>`;
}

let toastTimer;
function toast(msg, undo) {
  const t = $('#toast');
  t.innerHTML = esc(msg) + (undo ? ' <button type="button">Ongedaan</button>' : '');
  if (undo) t.querySelector('button').onclick = () => { undo(); t.classList.remove('show'); };
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), 4000);
}

/* ---------- Dialoog ---------- */
function openDialog(html, onSubmit) {
  const dlg = $('#dialog');
  const form = $('#dialog-form');
  form.innerHTML = html;
  form.onsubmit = (e) => {
    if (e.submitter?.value === 'cancel') return;
    const ok = onSubmit(new FormData(form), e.submitter);
    if (ok === false) e.preventDefault();
  };
  dlg.showModal();
  form.querySelector('input:not([type=checkbox]), select')?.focus();
}
const actions = (label = 'Opslaan') =>
  `<div class="actions"><button class="btn" value="cancel" formnovalidate>Annuleren</button><button class="btn primary" value="ok">${label}</button></div>`;

/* ---------- Taken-logica ---------- */
function addInterval(date, repeat) {
  const d = new Date(date + 'T12:00');
  if (repeat === 'daily') d.setDate(d.getDate() + 1);
  if (repeat === 'weekly') d.setDate(d.getDate() + 7);
  if (repeat === 'monthly') d.setMonth(d.getMonth() + 1);
  return d.toISOString().slice(0, 10);
}
const REPEAT = { none: 'Eenmalig', daily: 'Dagelijks', weekly: 'Wekelijks', monthly: 'Maandelijks' };

function completeTask(task, by) {
  state.history.push({ id: uid(), task: task.title, by: by || task.assignee || '', at: Date.now() });
  if (task.repeat !== 'none') {
    let next = addInterval(task.due || today(), task.repeat);
    while (next < today()) next = addInterval(next, task.repeat);
    task.due = next;
    // Wisselbeurt: roteer naar het volgende huisgenoot als dat aan staat
    if (task.rotate && state.members.length > 1) {
      const i = state.members.findIndex((m) => m.id === task.assignee);
      task.assignee = state.members[(i + 1) % state.members.length].id;
    }
    toast(`Top! Volgende keer: ${fmtDate(task.due)}${task.rotate ? ' — ' + nameOf(task.assignee) : ''}`);
  } else {
    task.done = true;
    toast('Taak afgerond 🎉');
  }
}

function weekScores() {
  const since = Date.now() - 7 * 864e5;
  const scores = Object.fromEntries(state.members.map((m) => [m.id, 0]));
  state.history.filter((h) => h.at >= since && h.by in scores).forEach((h) => scores[h.by]++);
  return state.members.map((m) => ({ ...m, score: scores[m.id] })).sort((a, b) => b.score - a.score);
}

/* ---------- Kosten-logica ---------- */
function balances() {
  const bal = Object.fromEntries(state.members.map((m) => [m.id, 0]));
  for (const e of state.expenses) {
    const split = e.split.filter((id) => id in bal);
    if (!split.length || !(e.paidBy in bal)) continue;
    bal[e.paidBy] += e.amount;
    const share = Math.floor(e.amount / split.length);
    let rest = e.amount - share * split.length;
    for (const id of split) { bal[id] -= share + (rest > 0 ? 1 : 0); rest--; }
  }
  return bal;
}
function settlements(bal) {
  const debt = Object.entries(bal).filter(([, v]) => v < 0).map(([id, v]) => ({ id, v: -v })).sort((a, b) => b.v - a.v);
  const cred = Object.entries(bal).filter(([, v]) => v > 0).map(([id, v]) => ({ id, v })).sort((a, b) => b.v - a.v);
  const out = [];
  let i = 0, j = 0;
  while (i < debt.length && j < cred.length) {
    const amt = Math.min(debt[i].v, cred[j].v);
    if (amt > 0) out.push({ from: debt[i].id, to: cred[j].id, amount: amt });
    debt[i].v -= amt; cred[j].v -= amt;
    if (!debt[i].v) i++;
    if (!cred[j].v) j++;
  }
  return out;
}

/* ---------- Views ---------- */
function viewHome() {
  const openShop = state.shop.filter((s) => !s.done).length;
  const due = state.tasks.filter((t) => !t.done && t.due && t.due <= today());
  const bal = balances();
  const settle = settlements(bal);
  const scores = weekScores();
  const max = Math.max(1, ...scores.map((s) => s.score));
  const hour = new Date().getHours();
  const greet = hour < 12 ? 'Goedemorgen' : hour < 18 ? 'Goedemiddag' : 'Goedenavond';

  return `
    <p class="muted" style="margin:0 0 12px">${greet}, ${esc(state.household)} 👋</p>
    <div class="stats">
      <button class="stat" data-go="shop"><b>${openShop}</b><span>op de lijst</span></button>
      <button class="stat" data-go="tasks"><b>${due.length}</b><span>taken vandaag</span></button>
      <button class="stat" data-go="costs"><b>${settle.length}</b><span>te verrekenen</span></button>
    </div>

    <section class="card">
      <h2>Vandaag te doen</h2>
      ${due.length ? `<ul class="list">${due.map(taskItem).join('')}</ul>` : empty('🌿', 'Niks meer voor vandaag. Lekker!')}
    </section>

    <section class="card">
      <h2>Toppers van de week</h2>
      ${scores.length ? scores.map((s, i) => `
        <div class="item">
          ${avatar(s.id)}
          <div class="grow">
            <div class="title">${i === 0 && s.score ? '🏆 ' : ''}${esc(s.name)}</div>
            <div style="height:6px;background:var(--line);border-radius:6px;margin-top:4px">
              <div style="height:100%;width:${(s.score / max) * 100}%;background:${s.color};border-radius:6px"></div>
            </div>
          </div>
          <b>${s.score}</b>
        </div>`).join('') : ''}
      <p class="muted small" style="margin:8px 0 0">Afgeronde taken in de afgelopen 7 dagen.</p>
    </section>

    <section class="card">
      <h2>Wie krijgt wat?</h2>
      ${settle.length ? settle.map((s) => `<div class="balance"><span>${esc(nameOf(s.from))} → ${esc(nameOf(s.to))}</span><b>${euro(s.amount)}</b></div>`).join('')
        : empty('🤝', 'Alles is verrekend.')}
    </section>`;
}

function shopItem(s) {
  return `
    <li class="item ${s.done ? 'done' : ''}" data-id="${s.id}">
      <button class="check" data-act="toggle-shop" aria-label="${s.done ? 'Terugzetten' : 'Afvinken'}: ${esc(s.name)}">${s.done ? '✓' : ''}</button>
      <div class="grow">
        <div class="title">${esc(s.name)}</div>
        ${s.by ? `<div class="muted small">door ${esc(nameOf(s.by))}</div>` : ''}
      </div>
      <button class="icon-btn" data-act="del-shop" aria-label="Verwijder ${esc(s.name)}">✕</button>
    </li>`;
}

function viewShop() {
  const items = state.shop.filter((s) => (shopFilter === 'open' ? !s.done : s.done));
  const doneCount = state.shop.filter((s) => s.done).length;
  const recent = [...new Set(state.shop.filter((s) => s.done).map((s) => s.name))].slice(0, 8);
  return `
    <form class="add-row" id="shop-add" autocomplete="off">
      <input type="text" name="name" placeholder="Wat moet er gehaald worden?" aria-label="Nieuw product" required maxlength="80">
      <button class="btn primary">Toevoegen</button>
    </form>
    <div class="seg">
      <button class="${shopFilter === 'open' ? 'on' : ''}" data-shopfilter="open">Te halen</button>
      <button class="${shopFilter === 'done' ? 'on' : ''}" data-shopfilter="done">In het mandje (${doneCount})</button>
    </div>
    <section class="card">
      ${items.length ? `<ul class="list">${items.map(shopItem).join('')}</ul>`
        : shopFilter === 'open' ? empty('🛒', 'De lijst is leeg. Voeg hierboven iets toe.') : empty('🧺', 'Nog niks afgevinkt.')}
      ${shopFilter === 'done' && doneCount ? `<button class="btn danger block" data-act="clear-shop" style="margin-top:10px">Mandje leegmaken</button>` : ''}
    </section>
    ${shopFilter === 'open' && recent.length ? `
      <section class="card">
        <h2>Snel opnieuw toevoegen</h2>
        <div class="seg">${recent.map((n) => `<button data-readd="${esc(n)}">+ ${esc(n)}</button>`).join('')}</div>
      </section>` : ''}`;
}

function taskItem(t) {
  const late = t.due && t.due < today() && !t.done;
  return `
    <li class="item ${t.done ? 'done' : ''}" data-id="${t.id}">
      <button class="check" data-act="toggle-task" aria-label="${t.done ? 'Heropenen' : 'Afronden'}: ${esc(t.title)}">${t.done ? '✓' : ''}</button>
      <div class="grow" data-act="edit-task" style="cursor:pointer">
        <div class="title">${esc(t.title)}</div>
        <div class="small">
          ${t.due ? `<span class="chip ${late ? 'late' : ''}">${late ? 'Te laat · ' : ''}${fmtDate(t.due)}</span>` : ''}
          ${t.repeat !== 'none' ? `<span class="chip">🔁 ${REPEAT[t.repeat]}${t.rotate ? ' · wisselt' : ''}</span>` : ''}
        </div>
      </div>
      ${avatar(t.assignee)}
    </li>`;
}

function viewTasks() {
  let list = state.tasks.filter((t) => !t.done);
  if (taskFilter !== 'all' && taskFilter !== 'done') list = list.filter((t) => t.assignee === taskFilter);
  if (taskFilter === 'done') list = state.tasks.filter((t) => t.done);
  list.sort((a, b) => (a.due || '9999').localeCompare(b.due || '9999'));
  return `
    <button class="btn primary block" data-act="new-task" style="margin-bottom:12px">+ Nieuwe taak</button>
    <div class="seg">
      <button class="${taskFilter === 'all' ? 'on' : ''}" data-taskfilter="all">Alle</button>
      ${state.members.map((m) => `<button class="${taskFilter === m.id ? 'on' : ''}" data-taskfilter="${m.id}">${esc(m.name)}</button>`).join('')}
      <button class="${taskFilter === 'done' ? 'on' : ''}" data-taskfilter="done">Afgerond</button>
    </div>
    <section class="card">
      ${list.length ? `<ul class="list">${list.map(taskItem).join('')}</ul>` : empty('✨', 'Geen taken hier.')}
    </section>`;
}

function viewCosts() {
  const bal = balances();
  const settle = settlements(bal);
  const recent = [...state.expenses].sort((a, b) => b.date.localeCompare(a.date) || b.created - a.created);
  const total = state.expenses.filter((e) => !e.settle).reduce((s, e) => s + e.amount, 0);
  return `
    <button class="btn primary block" data-act="new-expense" style="margin-bottom:12px">+ Uitgave toevoegen</button>
    <section class="card">
      <h2>Saldo</h2>
      ${state.members.map((m) => `
        <div class="balance">
          <span style="display:flex;align-items:center;gap:8px">${avatar(m.id)}${esc(m.name)}</span>
          <span class="${bal[m.id] > 0 ? 'pos' : bal[m.id] < 0 ? 'neg' : 'muted'}">${bal[m.id] > 0 ? '+' : ''}${euro(bal[m.id])}</span>
        </div>`).join('')}
      ${settle.map((s, i) => `
        <div class="settle">
          <div><b>${esc(nameOf(s.from))}</b> betaalt <b>${euro(s.amount)}</b> aan <b>${esc(nameOf(s.to))}</b></div>
          <button class="btn" data-settle="${i}" style="margin-top:8px">Markeer als betaald</button>
        </div>`).join('')}
      <p class="muted small" style="margin:10px 0 0">Totaal uitgegeven: ${euro(total)}</p>
    </section>
    <section class="card">
      <h2>Uitgaven</h2>
      ${recent.length ? `<ul class="list">${recent.map((e) => `
        <li class="item" data-id="${e.id}">
          ${avatar(e.paidBy)}
          <div class="grow" ${e.settle ? '' : 'data-act="edit-expense" style="cursor:pointer"'}>
            <div class="title">${e.settle ? '🤝 ' : ''}${esc(e.desc)}</div>
            <div class="muted small">${fmtDate(e.date)} · ${esc(nameOf(e.paidBy))} betaalde${e.settle ? '' : ` · gedeeld door ${e.split.length}`}</div>
          </div>
          <b>${euro(e.amount)}</b>
          <button class="icon-btn" data-act="del-expense" aria-label="Verwijder ${esc(e.desc)}">✕</button>
        </li>`).join('')}</ul>` : empty('💶', 'Nog geen uitgaven. Boodschappen gedaan? Zet ze erin!')}
    </section>`;
}

/* ---------- Formulieren ---------- */
function taskDialog(task) {
  const t = task || { title: '', assignee: state.members[0]?.id || '', due: today(), repeat: 'none', rotate: false };
  openDialog(`
    <h3>${task ? 'Taak bewerken' : 'Nieuwe taak'}</h3>
    <label>Wat moet er gebeuren?<input type="text" name="title" value="${esc(t.title)}" required maxlength="80" placeholder="Bijv. vuilnis buiten zetten"></label>
    <label>Wie?<select name="assignee">${memberOptions(t.assignee, true)}</select></label>
    <label>Wanneer?<input type="date" name="due" value="${esc(t.due || '')}"></label>
    <label>Herhalen<select name="repeat">${Object.entries(REPEAT).map(([k, v]) => `<option value="${k}" ${t.repeat === k ? 'selected' : ''}>${v}</option>`).join('')}</select></label>
    <div class="checks"><label><input type="checkbox" name="rotate" ${t.rotate ? 'checked' : ''}> Om de beurt (wisselt na afronden)</label></div>
    ${task ? `<button class="btn danger" value="delete">Taak verwijderen</button>` : ''}
    ${actions()}`, (fd, submitter) => {
    if (task && submitter?.value === 'delete') {
      const idx = state.tasks.indexOf(task);
      state.tasks.splice(idx, 1);
      save();
      toast('Taak verwijderd', () => { state.tasks.splice(idx, 0, task); save(); });
      return;
    }
    const data = {
      title: fd.get('title').trim(),
      assignee: fd.get('assignee'),
      due: fd.get('due'),
      repeat: fd.get('repeat'),
      rotate: fd.get('rotate') === 'on',
    };
    if (task) Object.assign(task, data);
    else state.tasks.push({ id: uid(), done: false, ...data });
    save();
  });
}

function expenseDialog(exp) {
  const e = exp || { desc: '', amount: '', paidBy: state.members[0]?.id, split: state.members.map((m) => m.id), date: today() };
  openDialog(`
    <h3>${exp ? 'Uitgave bewerken' : 'Nieuwe uitgave'}</h3>
    <label>Omschrijving<input type="text" name="desc" value="${esc(e.desc)}" required maxlength="80" placeholder="Bijv. Albert Heijn"></label>
    <label>Bedrag (€)<input type="number" name="amount" step="0.01" min="0.01" inputmode="decimal" value="${e.amount ? (e.amount / 100).toFixed(2) : ''}" required></label>
    <label>Betaald door<select name="paidBy">${memberOptions(e.paidBy)}</select></label>
    <label>Datum<input type="date" name="date" value="${esc(e.date)}" required></label>
    <fieldset style="border:0;padding:0;margin:0">
      <legend class="muted small" style="margin-bottom:6px">Gedeeld met</legend>
      <div class="checks">${state.members.map((m) => `<label><input type="checkbox" name="split" value="${m.id}" ${e.split.includes(m.id) ? 'checked' : ''}> ${esc(m.name)}</label>`).join('')}</div>
    </fieldset>
    ${actions()}`, (fd) => {
    const split = fd.getAll('split');
    if (!split.length) { toast('Kies minstens één persoon om mee te delen'); return false; }
    const data = {
      desc: fd.get('desc').trim(),
      amount: Math.round(parseFloat(fd.get('amount')) * 100),
      paidBy: fd.get('paidBy'),
      date: fd.get('date'),
      split,
    };
    if (exp) Object.assign(exp, data);
    else state.expenses.push({ id: uid(), created: Date.now(), ...data });
    save();
  });
}

function setupDialog(first = false) {
  const rows = (state.members.length ? state.members : [{ name: '' }, { name: '' }])
    .map((m, i) => `<input type="text" name="member" value="${esc(m.name)}" placeholder="Naam ${i + 1}" maxlength="24" aria-label="Naam huisgenoot ${i + 1}">`).join('');
  openDialog(`
    <h3>${first ? 'Welkom bij Onze 🏡' : 'Huishouden'}</h3>
    ${first ? `<p class="muted" style="margin:0">Boodschappen, taken en kosten — samen geregeld. Wie wonen er in huis?</p>` : ''}
    <label>Naam van jullie huis<input type="text" name="household" value="${esc(state.household)}" maxlength="40" required></label>
    <div id="member-rows" style="display:grid;gap:8px">${rows}</div>
    <button type="button" class="btn" id="add-member">+ Huisgenoot</button>
    ${first ? `<div class="actions"><button class="btn primary block" value="ok">Aan de slag</button></div>` : actions()}`, (fd) => {
    const names = fd.getAll('member').map((n) => n.trim()).filter(Boolean);
    if (!names.length) { toast('Voeg minstens één naam toe'); return false; }
    state.household = fd.get('household').trim();
    const old = state.members;
    state.members = names.map((name, i) => old[i] ? { ...old[i], name } : { id: uid(), name, color: COLORS[i % COLORS.length] });
    if (first) seedExamples();
    save();
  });
  $('#add-member').onclick = () => {
    const n = $('#member-rows').children.length + 1;
    $('#member-rows').insertAdjacentHTML('beforeend', `<input type="text" name="member" placeholder="Naam ${n}" maxlength="24" aria-label="Naam huisgenoot ${n}">`);
    $('#member-rows').lastElementChild.focus();
  };
}

function seedExamples() {
  const [a, b] = state.members;
  ['Melk', 'Brood', 'Koffie'].forEach((name) => state.shop.push({ id: uid(), name, done: false, by: a.id }));
  state.tasks.push(
    { id: uid(), title: 'Vuilnis buiten zetten', assignee: a.id, due: today(), repeat: 'weekly', rotate: true, done: false },
    { id: uid(), title: 'Badkamer schoonmaken', assignee: (b || a).id, due: addInterval(today(), 'daily'), repeat: 'weekly', rotate: true, done: false },
  );
}

function settingsDialog() {
  openDialog(`
    <h3>Instellingen</h3>
    <button type="button" class="btn" id="s-household">Huis & huisgenoten aanpassen</button>
    <button type="button" class="btn" id="s-export">Back-up downloaden</button>
    <label class="btn" style="display:flex;align-items:center;justify-content:center;color:var(--ink);font-size:1rem">
      Back-up terugzetten<input type="file" id="s-import" accept="application/json" hidden>
    </label>
    <button type="button" class="btn danger" id="s-reset">Alles wissen</button>
    <p class="muted small" style="margin:0">Je gegevens staan alleen op dit apparaat. Gebruik een back-up om ze over te zetten naar een ander toestel.</p>
    <div class="actions"><button class="btn" value="cancel">Sluiten</button></div>`, () => {});
  $('#s-household').onclick = () => { $('#dialog').close(); setupDialog(); };
  $('#s-export').onclick = () => {
    const blob = new Blob([JSON.stringify(state, null, 2)], { type: 'application/json' });
    const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(blob), download: `onze-backup-${today()}.json` });
    a.click();
    URL.revokeObjectURL(a.href);
  };
  $('#s-import').onchange = async (e) => {
    try {
      const data = JSON.parse(await e.target.files[0].text());
      if (!Array.isArray(data.members)) throw new Error();
      state = { ...emptyState(), ...data };
      save();
      $('#dialog').close();
      toast('Back-up teruggezet');
    } catch { toast('Dit is geen geldige back-up'); }
  };
  $('#s-reset').onclick = () => {
    if (!confirm('Weet je zeker dat je alles wilt wissen?')) return;
    state = emptyState();
    localStorage.removeItem(KEY);
    $('#dialog').close();
    render();
    setupDialog(true);
  };
}

/* ---------- Render & events ---------- */
function render() {
  $('#title').textContent = state.household || 'Onze';
  document.querySelectorAll('.tab').forEach((b) => {
    b.classList.toggle('active', b.dataset.tab === tab);
    b.setAttribute('aria-current', b.dataset.tab === tab ? 'page' : 'false');
  });
  const views = { home: viewHome, shop: viewShop, tasks: viewTasks, costs: viewCosts };
  $('#view').innerHTML = views[tab]();
}

function go(next) {
  tab = next;
  render();
  window.scrollTo(0, 0);
}

document.querySelector('.tabbar').addEventListener('click', (e) => {
  const b = e.target.closest('[data-tab]');
  if (b) go(b.dataset.tab);
});
$('#settings-btn').onclick = settingsDialog;

$('#view').addEventListener('submit', (e) => {
  if (e.target.id !== 'shop-add') return;
  e.preventDefault();
  const input = e.target.name;
  const names = input.value.split(',').map((s) => s.trim()).filter(Boolean);
  names.forEach((name) => state.shop.unshift({ id: uid(), name, done: false, by: state.members[0]?.id }));
  save();
  $('#shop-add input').focus();
});

$('#view').addEventListener('click', (e) => {
  const el = e.target.closest('[data-act],[data-go],[data-shopfilter],[data-taskfilter],[data-readd],[data-settle]');
  if (!el) return;
  const id = el.closest('[data-id]')?.dataset.id;
  const d = el.dataset;

  if (d.go) return go(d.go);
  if (d.shopfilter) { shopFilter = d.shopfilter; return render(); }
  if (d.taskfilter) { taskFilter = d.taskfilter; return render(); }
  if (d.readd) {
    const existing = state.shop.find((s) => s.name === d.readd && s.done);
    if (existing) existing.done = false;
    return save();
  }
  if (d.settle !== undefined) {
    const s = settlements(balances())[+d.settle];
    if (!s) return;
    const rec = { id: uid(), created: Date.now(), settle: true, desc: `Terugbetaling aan ${nameOf(s.to)}`, amount: s.amount, paidBy: s.from, split: [s.to], date: today() };
    state.expenses.push(rec);
    save();
    return toast('Verrekend!', () => { state.expenses = state.expenses.filter((x) => x !== rec); save(); });
  }

  switch (d.act) {
    case 'toggle-shop': {
      const s = state.shop.find((x) => x.id === id);
      s.done = !s.done;
      return save();
    }
    case 'del-shop': {
      const idx = state.shop.findIndex((x) => x.id === id);
      const [s] = state.shop.splice(idx, 1);
      save();
      return toast(`${s.name} verwijderd`, () => { state.shop.splice(idx, 0, s); save(); });
    }
    case 'clear-shop': {
      const before = state.shop;
      state.shop = state.shop.filter((s) => !s.done);
      shopFilter = 'open';
      save();
      return toast('Mandje leeggemaakt', () => { state.shop = before; save(); });
    }
    case 'toggle-task': {
      const t = state.tasks.find((x) => x.id === id);
      if (t.done) { t.done = false; return save(); }
      if (!t.assignee && state.members.length > 1) {
        return openDialog(`
          <h3>Wie heeft het gedaan?</h3>
          <label>Huisgenoot<select name="by">${memberOptions(state.members[0].id)}</select></label>
          ${actions('Afronden')}`, (fd) => { completeTask(t, fd.get('by')); save(); });
      }
      completeTask(t, t.assignee || state.members[0]?.id);
      return save();
    }
    case 'new-task': return taskDialog();
    case 'edit-task': return taskDialog(state.tasks.find((x) => x.id === id));
    case 'new-expense': return expenseDialog();
    case 'edit-expense': return expenseDialog(state.expenses.find((x) => x.id === id));
    case 'del-expense': {
      const idx = state.expenses.findIndex((x) => x.id === id);
      const [x] = state.expenses.splice(idx, 1);
      save();
      return toast('Uitgave verwijderd', () => { state.expenses.splice(idx, 0, x); save(); });
    }
  }
});

// Eerste keer: het huishouden moet ingesteld worden voordat je verder kunt
$('#dialog').addEventListener('cancel', (e) => {
  if (!state.members.length) e.preventDefault();
});

/* ---------- Start ---------- */
render();
if (!state.members.length) setupDialog(true);

if ('serviceWorker' in navigator && location.protocol !== 'file:') {
  navigator.serviceWorker.register('sw.js').catch(() => {});
}
