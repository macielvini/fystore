const brl = c => (c / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
const DIMS = { category: 'categoria', type: 'tipo', brand: 'marca', band: 'preço' };
let catalog, byId, state, category = 'Todas', current = null, tab = 'foryou';

// one client per tab; survives page reloads
const newClient = () => { const id = crypto.randomUUID(); sessionStorage.setItem('client', id); return id; };
let client = sessionStorage.getItem('client') || newClient();

async function send(action, extra = {}) {
  const res = await fetch('/api/event', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ client, action, current, ...extra }) });
  const data = await res.json();
  $('#msg').textContent = res.ok ? '' : data.error;
  if (res.ok) {
    if (data.revision !== catalog.revision) await loadCatalog(); // product created or edited in admin
    state = data;
    render();
  }
  return res.ok;
}

const view = (id, origin, position) => { current = id; send('view', { product: id, origin, position }); scrollTo(0, 0); };
const add = (id, origin, position) => send('add', { product: id, origin, position });

function card(p, origin, position, why) {
  const box = el('article');
  const actions = el('div', '', { className: 'actions' });
  actions.append(
    el('button', 'Ver', { onclick: () => view(p.id, origin, position), ariaLabel: `Ver ${p.name}` }),
    el('button', p.stock ? 'Adicionar' : 'Esgotado', { disabled: !p.stock, onclick: () => add(p.id, origin, position) }));
  box.append(el('h3', p.name), el('small', p.category), el('p', brl(p.price), { className: 'price' }));
  if (why) box.append(el('p', why, { className: 'why' }));
  box.append(actions);
  return box;
}

function line(text, value, button) {
  const li = el('li');
  li.append(el('span', text), el('span', value), button || el('span'));
  return li;
}

// tabs are hidden during a search or product view; otherwise show the selected one
function showTab() {
  const hide = !!found || !!current;
  $('.tabs').hidden = hide;
  for (const b of document.querySelectorAll('[data-tab]')) {
    b.ariaPressed = String(b.dataset.tab === tab);
    $(`#${b.dataset.tab}`).hidden = hide || b.dataset.tab !== tab;
  }
}
for (const b of document.querySelectorAll('[data-tab]')) b.onclick = () => { tab = b.dataset.tab; showTab(); };

function render() {
  const { blocks } = state;
  $('#who').replaceChildren(...state.clients.map(c => el('option', c.name, { value: c.id, selected: c.id === client })));

  for (const name of ['home', 'similar', 'goes_with', 'after_buy']) {
    $(`#${name} .grid`).replaceChildren(...blocks[name].map((r, i) => card(byId[r.id], name, i, r.reason)));
    $(`#${name}`).hidden = !blocks[name].length;
  }

  renderSearch();

  const p = byId[current];
  $('#detail').hidden = !p;
  if (p) $('#detail').replaceChildren(
    el('h2', p.name),
    el('p', `${p.category} · ${p.type} · marca ${p.brand} · faixa de preço: ${p.band}`),
    el('p', brl(p.price), { className: 'price' }),
    el('button', p.stock ? 'Adicionar ao carrinho' : 'Esgotado', { disabled: !p.stock, onclick: () => add(p.id, 'product', 0) }),
    el('button', 'Fechar', { onclick: () => { current = null; send('open'); } }));

  $('#catalog nav').replaceChildren(...['Todas', ...catalog.categories].map(c =>
    el('button', c, { ariaPressed: String(c === category), onclick: () => { category = c; render(); } })));
  $('#catalog .grid').replaceChildren(...catalog.products
    .filter(p => category === 'Todas' || p.category === category)
    .map((p, i) => card(p, 'catalog', i)));

  $('#cart').replaceChildren(...state.cart.map(({ id, qty }) => line(`${qty}x ${byId[id].name}`, brl(byId[id].price * qty),
    el('button', '✕', { ariaLabel: `Remover ${byId[id].name}`, onclick: () => send('remove', { product: id, origin: 'cart' }) }))));
  $('#total').replaceChildren(el('span', 'Total'), el('span', brl(state.total)));
  $('#buy').disabled = !state.cart.length;

  $('#with_cart').hidden = !blocks.with_cart.length;
  $('#with_cart ul').replaceChildren(...blocks.with_cart.map((r, i) => {
    const li = line(byId[r.id].name, brl(byId[r.id].price),
      el('button', '+', { ariaLabel: `Adicionar ${byId[r.id].name}`, onclick: () => add(r.id, 'with_cart', i) }));
    li.firstChild.append(el('br'), el('small', r.reason));
    return li;
  }));

  $('#bars').replaceChildren(...Object.entries(state.interest).map(([name, share]) => {
    const bar = el('div', '', { className: 'bar' });
    bar.append(el('span', name), el('meter', '', { value: share, ariaLabel: name }), el('span', `${Math.round(share * 100)}%`));
    return bar;
  }));
  $('#points').replaceChildren(...state.points.map(t => line(`${DIMS[t.dim]}: ${t.value}`, t.points.toLocaleString('pt-BR'))));
  $('#reasons').replaceChildren(...blocks.home.map(r => el('li', `${byId[r.id].name}: ${r.reason}`, { style: 'display:block' })));
}

$('#buy').onclick = async () => {
  const total = state.total;
  if (await send('buy', { origin: 'cart' })) {
    tab = 'foryou'; // that is where "Complete sua compra" lives
    current = null; // closes the open product
    render();
    $('#msg').textContent = `Pedido confirmado: ${brl(total)} (demo, sem cobrança)`;
    scrollTo(0, 0);
  }
};
$('#reset').onclick = () => { clearSearch(); current = null; category = 'Todas'; send('reset'); };
const switchTo = () => { clearSearch(); current = null; category = 'Todas'; send('open'); };
$('#other').onclick = () => { client = newClient(); switchTo(); };
$('#who').onchange = e => { client = e.target.value; sessionStorage.setItem('client', client); switchTo(); };

async function loadCatalog() {
  catalog = await (await fetch('/api/catalog')).json();
  byId = Object.fromEntries(catalog.products.map(p => [p.id, p]));
}

loadCatalog().then(() => send('open'));
