const brl = c => (c / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
const form = $('dialog form');
let products = [], editing = null;

function row(...cells) {
  const tr = el('tr');
  for (const cell of cells) {
    const td = el('td');
    td.append(cell);
    tr.append(td);
  }
  return tr;
}

async function loadClients() {
  const clients = await (await fetch('/api/admin/clients')).json();
  $('#clients tbody').replaceChildren(...clients.map(c => row(
    c.name, c.events, c.failed, c.interest || '—',
    c.cart.length ? `${c.cart.map(i => `${i.qty}x ${i.name}`).join(', ')} (${brl(c.total)})` : '—',
    c.bought.join(', ') || '—',
    c.last ? new Date(c.last).toLocaleString('pt-BR') : '—',
    el('a', 'Ver logs', { href: `/logs?client=${encodeURIComponent(c.id)}` }))));
}

function renderProducts() {
  const term = $('#filter').value.trim().toLowerCase();
  $('#products tbody').replaceChildren(...products
    .filter(p => `${p.name} ${p.category} ${p.type} ${p.brand}`.toLowerCase().includes(term))
    .map(p => row(p.id, p.name, p.category, p.type, p.brand, brl(p.price), p.pop.toLocaleString('pt-BR'),
      p.stock ? 'Sim' : 'Esgotado', el('button', 'Editar', { onclick: () => edit(p), ariaLabel: `Editar ${p.name}` }))));
}

async function loadProducts() {
  products = (await (await fetch('/api/catalog')).json()).products;
  $('#types').replaceChildren(...[...new Set(products.map(p => p.type))].map(t => el('option', '', { value: t })));
  renderProducts();
}

function edit(p) {
  editing = p?.id ?? null;
  form.reset();
  $('#error').textContent = '';
  form.querySelector('h2').textContent = p ? `Editar produto ${p.id}` : 'Novo produto';
  const f = form.elements;
  if (p) {
    for (const key of ['name', 'category', 'type', 'brand', 'pop']) f[key].value = p[key];
    f.price.value = (p.price / 100).toFixed(2);
  } else f.pop.value = 0.5;
  f.stock.checked = p ? p.stock : true;
  $('dialog').showModal();
}

form.onsubmit = async e => {
  e.preventDefault();
  const f = form.elements;
  const body = {
    name: f.name.value, category: f.category.value, type: f.type.value, brand: f.brand.value,
    price: Math.round(f.price.valueAsNumber * 100), pop: f.pop.valueAsNumber, stock: f.stock.checked,
  };
  const res = await fetch('/api/admin/products' + (editing ? `/${editing}` : ''),
    { method: editing ? 'PUT' : 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (!res.ok) {
    const data = await res.json();
    $('#error').textContent = data.error || 'Dados inválidos, confira os campos.';
    return;
  }
  $('dialog').close();
  loadProducts();
};

for (const b of document.querySelectorAll('[data-tab]')) b.onclick = () => {
  for (const other of document.querySelectorAll('[data-tab]')) {
    other.ariaPressed = String(other === b);
    $(`#${other.dataset.tab}`).hidden = other !== b;
  }
  if (b.dataset.tab === 'clients') loadClients();
};
$('#new').onclick = () => edit(null);
$('#cancel').onclick = () => $('dialog').close();
$('#filter').oninput = renderProducts;
$('#refresh').onclick = loadClients;

loadClients();
loadProducts();
