const PAGE = 50;
let rows = [], status = '', selected = null, more = false, generation = 0;

async function fetchRows(before) {
  const query = new URLSearchParams({ limit: PAGE, status, client: $('#client').value.trim(), before: before || '' });
  for (const [key, value] of [...query]) if (!value) query.delete(key);
  for (const box of document.querySelectorAll('[type=checkbox]:not(:checked)')) query.append('exclude', box.value);
  return (await fetch(`/api/logs?${query}`)).json();
}

const badge = code => el('span', code, { className: code === 200 ? 'status' : 'status error' });
const when = at => el('time', new Date(at).toLocaleString('pt-BR'), { dateTime: at });
const json = (title, value) => [el('h3', title), el('pre', JSON.stringify(value, null, 2))];

const DIMS = { category: 'categoria', type: 'tipo', brand: 'marca', band: 'preço' };
const number = n => n.toLocaleString('pt-BR', { maximumFractionDigits: 2 });

const gainOf = c => c.gain ?? Math.max(c.after - c.before, 0); // old logs have no gain
const label = c => `${DIMS[c.dim]} ${c.value}`;

function changesTable(changes) {
  const table = el('table');
  for (const cells of [['Etiqueta', 'Antes', 'Depois'], ...changes.map(c => [label(c), number(c.before), number(c.after)])]) {
    const tr = table.insertRow();
    for (const cell of cells) tr.insertCell().textContent = cell;
  }
  return table;
}

function scoreSection(r) {
  if (r.status !== 200) return [];
  const title = el('h3', 'Pontuado nesta ação');
  const changes = r.response.points;
  if (!changes) return [title, el('p', 'Não registrado (evento anterior a este recurso).')];
  const gained = changes.filter(c => gainOf(c) > 0), lost = changes.filter(c => gainOf(c) <= 0);
  const chips = el('ul', '', { className: 'gains' });
  for (const c of gained) {
    const li = el('li');
    li.append(el('strong', `+${number(gainOf(c))}`), el('span', label(c)), el('small', `total ${number(c.after)}`));
    chips.append(li);
  }
  const parts = [title, gained.length ? chips : el('p', 'Nenhum ponto.', { className: 'none' })];
  if (lost.length) {
    const more = el('details');
    more.append(el('summary', `Perdas por decaimento ou remoção (${lost.length})`), changesTable(lost));
    parts.push(more);
  }
  return parts;
}

function showDetail(r) {
  selected = r.id;
  const info = el('dl');
  for (const [name, value] of [['ID', `evt_${r.id}`], ['Cliente', r.name ? `${r.name} (${r.client})` : r.client], ['Quando', when(r.at)], ['Status', badge(r.status)]]) {
    const dd = el('dd');
    dd.append(value);
    info.append(el('dt', name), dd);
  }
  const { points, ...response } = r.response; // points get their own table
  $('#detail').replaceChildren(el('h2', r.action), info, ...scoreSection(r), ...json('Requisição', r.request), ...json('Resposta', response));
  render();
}

function render() {
  $('#rows').replaceChildren(...rows.map(r => {
    const button = el('button', '', { onclick: () => showDetail(r), ariaCurrent: String(r.id === selected) });
    const summary = [r.action, r.request.term || r.request.type || (r.request.product ? `produto ${r.request.product}` : ''), r.name || r.client.slice(0, 8)].filter(Boolean).join(' · ');
    const text = el('span', summary, { className: 'summary' });
    const scored = (r.response.points || []).filter(c => c.dim === 'category' && gainOf(c) > 0);
    for (const c of scored) text.append(' ', el('b', `+${number(gainOf(c))} ${c.value}`, { className: 'gain' }));
    button.append(badge(r.status), el('span', `evt_${r.id}`, { className: 'mono' }), text, when(r.at));
    return button;
  }));
  $('#empty').hidden = !!rows.length;
  $('#more').hidden = !more;
}

// restarts the list; responses for old filters are discarded
async function reload() {
  const mine = ++generation;
  const page = await fetchRows();
  if (mine !== generation) return;
  rows = page;
  more = page.length === PAGE;
  render();
}

$('#more').onclick = async () => {
  const mine = generation;
  const page = await fetchRows(rows.at(-1).id);
  if (mine !== generation) return;
  rows.push(...page);
  more = page.length === PAGE;
  render();
};
for (const b of document.querySelectorAll('[data-status]')) b.onclick = () => {
  status = b.dataset.status;
  document.querySelectorAll('[data-status]').forEach(o => o.ariaPressed = String(o === b));
  reload();
};
$('#client').oninput = reload;
for (const box of document.querySelectorAll('[type=checkbox]')) box.onchange = reload;

// live: prepends new events without losing the pages already loaded
setInterval(async () => {
  const mine = generation;
  try {
    const fresh = (await fetchRows()).filter(r => !rows.length || r.id > rows[0].id);
    if (mine !== generation || !fresh.length || fresh[0].id <= (rows[0]?.id ?? 0)) return;
    rows.unshift(...fresh);
    render();
  } catch {} // server restarting
}, 2000);

// coming from admin: /logs?client=...
$('#client').value = new URLSearchParams(location.search).get('client') || '';
reload();
