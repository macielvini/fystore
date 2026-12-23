// search component; uses send, card, byId and state from shop.js
let found = null;

function renderSearch() {
  $('#found').hidden = !found;
  showTab();
  if (!found) return;
  $('#found h2').textContent = `Resultados para “${found.term}” (${found.ids.length})`;
  $('#found .grid').replaceChildren(...found.ids.length
    ? found.ids.map((id, i) => card(byId[id], 'search', i))
    : [el('p', 'Nada encontrado :(', { className: 'empty' })]);
}

function clearSearch() {
  found = null;
  $('#term').value = '';
  renderSearch();
}

$('#back').onclick = clearSearch;
// emptying the field (including the browser's ✕) or pressing Esc also closes the search
$('#term').oninput = () => { if (found && !$('#term').value) clearSearch(); };
$('#term').onkeydown = e => { if (e.key === 'Escape') clearSearch(); };

$('#search').onsubmit = async e => {
  e.preventDefault();
  const term = $('#term').value.trim();
  if (!term || !await send('search', { term, origin: 'search' })) return;
  found = { term, ids: state.results };
  renderSearch();
};
