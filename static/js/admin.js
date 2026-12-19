'use strict';

const $ = (s, r = document) => r.querySelector(s);
let state = { bookings: [], messages: [], fields: {}, now: null };

const fmtDate = (iso) => iso.split('-').reverse().join('.');
const money = (n) => `${n.toLocaleString('ru-RU').replace(/[\u00a0\u202f]/g, ' ')} ₸`;

async function api(url, options) {
  const res = await fetch(url, options);
  if (res.status === 401 && !url.includes('login')) { showLogin(); throw new Error('auth'); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) { throw new Error(data.error || 'Ошибка'); }
  return data;
}

function showLogin() {
  $('#login-form').hidden = false;
  $('#dashboard').hidden = true;
  $('#logout').hidden = true;
}

function cell(text, tag = 'td') {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}

function deleteButton(label, onClick) {
  const td = document.createElement('td');
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'btn btn--danger';
  b.textContent = label;
  b.addEventListener('click', onClick);
  td.append(b);
  return td;
}

function phoneCell(phone) {
  const td = document.createElement('td');
  const a = document.createElement('a');
  a.textContent = phone;
  a.href = 'tel:+' + phone.replace(/\D/g, '');
  td.append(a);
  return td;
}

function render() {
  const fieldFilter = $('#f-field').value;
  const dateFilter = $('#f-date').value;
  const when = $('#f-when').value;
  const today = state.now ? state.now.date : '';

  const list = state.bookings.filter((b) =>
    (!fieldFilter || b.field === fieldFilter) &&
    (!dateFilter || b.date === dateFilter) &&
    (when === 'all' || b.date >= today));

  $('#count').textContent = `Показано: ${list.length} из ${state.bookings.length}`;
  const rows = $('#rows');
  rows.textContent = '';
  list.forEach((b) => {
    const tr = document.createElement('tr');
    if (b.date < today) { tr.className = 'is-past'; }
    tr.append(
      cell(String(b.no)), cell(fmtDate(b.date)), cell(`${b.start} – ${b.end}`),
      cell(state.fields[b.field] ? state.fields[b.field].title : b.field),
      cell(b.name), phoneCell(b.phone), cell(String(b.players)), cell(money(b.total)),
      deleteButton('Удалить', () => removeBooking(b))
    );
    rows.append(tr);
  });
  $('#empty').hidden = list.length > 0;

  const msgRows = $('#msg-rows');
  msgRows.textContent = '';
  state.messages.forEach((m) => {
    const tr = document.createElement('tr');
    tr.append(cell(new Date(m.createdAt).toLocaleString('ru-RU')), cell(m.name), phoneCell(m.phone), cell(m.message),
      deleteButton('Удалить', async () => {
        if (!confirm('Удалить сообщение?')) { return; }
        await api(`/api/messages/${m.id}`, { method: 'DELETE' });
        load();
      }));
    msgRows.append(tr);
  });
  $('#msg-empty').hidden = state.messages.length > 0;
}

async function removeBooking(b) {
  const title = state.fields[b.field] ? state.fields[b.field].title : b.field;
  if (!confirm(`Удалить бронь №${b.no}?\n${b.name}, ${fmtDate(b.date)} ${b.start}–${b.end}, ${title}\nВремя снова станет свободным.`)) { return; }
  try {
    await api(`/api/bookings/${b.id}`, { method: 'DELETE' });
  } catch (e) { alert(e.message); }
  load();
}

async function load() {
  try {
    const [bookings, messages, fields, config] = await Promise.all([
      api('/api/bookings'), api('/api/messages'), api('/api/fields'), api('/api/config')
    ]);
    state = {
      bookings, messages, now: config.now,
      fields: Object.fromEntries(fields.map((f) => [f.id, f]))
    };
  } catch (e) { return; }
  $('#login-form').hidden = true;
  $('#dashboard').hidden = false;
  $('#logout').hidden = false;

  const select = $('#f-field');
  if (select.options.length === 1) {
    Object.entries(state.fields).forEach(([id, f]) => {
      const o = document.createElement('option');
      o.value = id; o.textContent = f.title; select.append(o);
    });
  }
  render();
}

$('#login-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  $('#login-error').textContent = '';
  try {
    await api('/api/admin/login', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ password: $('#password').value })
    });
    $('#password').value = '';
    load();
  } catch (err) { $('#login-error').textContent = err.message; }
});

$('#logout').addEventListener('click', async () => {
  await fetch('/api/admin/logout', { method: 'POST' });
  showLogin();
});
['f-field', 'f-date', 'f-when'].forEach((id) => $('#' + id).addEventListener('change', render));
$('#f-reset').addEventListener('click', () => {
  $('#f-field').value = ''; $('#f-date').value = ''; $('#f-when').value = 'upcoming'; render();
});

showLogin();
load();
setInterval(() => { if (!$('#dashboard').hidden) { load(); } }, 30000);
