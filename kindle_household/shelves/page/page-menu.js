// The menu: every view of a shelf with how many rows it has. pages.py puts this file into the page;
// tests/page-menu.test.js runs it in node. What a view shows is decided in page-items.js.

// second: the reader whose devices Amazon tells apart, or undefined with one reader. other: the name of whoever is not `me`.
// looking: it is somebody else's shelf, and what they still have to answer is theirs to answer.
function menuGroups({ me, second, other, looking }) {
  const views = list => list.filter(Boolean).map(([id, name]) => ({ id, name }));
  return [
    { name: '', views: views([['all', 'Reading'], ['next', 'Next book is out'], ['borrow', 'Borrowed now'], second && me === second.id && ['kindle', `On ${second.name}’s devices now`], ['caught', 'Caught up'],
      ['soon', 'Next one announced'], ['started', 'Only book 1 so far'], ['gaps', 'Missing books']]) },
    ...(looking ? [] : [{ name: 'To sort', views: views([['unfiled', 'Nobody’s yet'], second && ['undecided', 'Undecided'], ['recs', 'You might like']]) }]),
    { name: 'Put away', views: views([['paused', 'Paused'], ['finished', 'Finished'], ['dropped', 'Dropped'], ['hidden', 'Hidden'], !looking && ['ignored', 'Ignored']]) },
    { name: 'Library', views: views([['single', 'Single books'], second && ['shared', `${other} reads too`], ['stats', 'Stats']]) },
  ];
}
const viewsOf = groups => groups.flatMap(g => g.views);
// Dismissed suggestions are a part of "You might like" and not in the menu.
const viewName = (groups, id) => id === 'norecs' ? 'Dismissed' : viewsOf(groups).find(v => v.id === id).name;

// The same question the list asks, without a search: a count that differs from the rows looks like lost books.
function menuCounts(groups, { items, matches, loans, recs }) {
  const counted = { borrow: loans, recs };
  return Object.fromEntries(viewsOf(groups).filter(v => v.id !== 'stats')
    .map(({ id }) => [id, counted[id] ?? items.filter(({ s, v }) => matches(s, v, { filter: id, q: '', genre: '', narrow: '' })).length]));
}
// off: from uncounted() in page-sync.js.
const unknownViews = (groups, off) => viewsOf(groups).map(v => v.id).filter(id => id !== 'stats' && (off === 'all' || off === 'next' && ['next', 'caught', 'soon', 'started', 'recs'].includes(id)));

// hardcover: whether there is a token, without which no suggestions are ever made.
const emptyText = (id, other, hardcover) => ({ next: 'No next book is out right now.', borrow: 'Nothing is borrowed right now.', kindle: 'None of these are on a device right now.', caught: 'You are not caught up with any series right now.',
  soon: 'No next book is announced.', started: 'No series here has only its first book.', gaps: 'No series here skips a book.',
  unfiled: 'Nothing new to sort. New series and books show up here after the weekly sync.', undecided: `Nothing to decide. What ${other} takes and you have not answered yet shows up here.`,
  ignored: 'Nothing is ignored.', recs: hardcover ? 'No suggestions yet. They are made after the weekly sync, from what is on your shelf.' : 'Suggestions come from Hardcover, a free service for readers, and it is not set up yet. Settings says how. It takes somebody who manages Home Assistant.', norecs: 'Nothing is dismissed. “Not for me” under a suggestion puts it here.',
  paused: 'Nothing is paused.', finished: 'Nothing is marked finished.', dropped: 'Nothing is dropped.', hidden: 'Nothing is hidden.', shared: `Nothing here is also read by ${other}.`,
  single: 'There are no single books on this shelf.', all: 'Nothing is on this shelf yet.' }[id]);

// link: gives the address of a view, for a page that does not show the views itself.
const menuHtml = (groups, esc, link) => groups.map((g, i) => `<div class="menu-group" role="group"${g.name ? ` aria-labelledby="menu-${i}"` : ' aria-label="Reading"'}>${g.name ? `<h2 id="menu-${i}">${esc(g.name)}</h2>` : ''}`
  + g.views.map(v => `<${link ? `a class="view" href="${link(v.id).replace(/&/g, '&amp;')}"` : `button class="view" type="button" data-filter="${v.id}"`}><span>${esc(v.name)}</span>${v.id === 'stats' ? '' : `<span class="n" id="n-${v.id}"></span>`}</${link ? 'a' : 'button'}>`).join('') + '</div>').join('');

// Relative, like every address here. more: view or help.
function shelfLink({ shelf, viewer, ...more }) {
  const asks = new URLSearchParams({ ...(shelf === viewer ? {} : { shelf }), ...more }).toString();
  return './' + (asks && '?' + asks);
}
function askedView(search, groups) {
  const id = new URLSearchParams(search).get('view');
  return viewsOf(groups).some(v => v.id === id) ? id : null;
}
// A list and not links beside each other, which stop fitting with a third reader. One's own shelf comes first.
const placesHtml = (readers, { shelf, viewer }, esc) => readers.length < 2 ? '' : `<select id="shelf-pick" aria-label="Whose shelf">${[...readers].sort((a, b) => (b.id === viewer) - (a.id === viewer))
  .map(r => `<option value="${shelfLink({ shelf: r.id, viewer })}"${r.id === shelf ? ' selected' : ''}>${r.id === viewer ? 'My shelf' : esc(r.name) + '’s shelf'}</option>`).join('')}</select>`;
function openShelf(select) {
  const to = select.value;
  for (const o of select.options) o.selected = o.defaultSelected;   // coming back with the browser's button shows this page again as it was left
  location.href = to;
}

// Settings has no library to count, so it shows what the shelf showed last.
const menuKey = shelf => 'series-shelf-menu-' + shelf;
function keptMenu(storage, shelf) {
  try { return { n: {}, ...JSON.parse(storage.getItem(menuKey(shelf))) }; } catch (e) { return { n: {} }; }
}
function keepMenu(storage, shelf, shown) {
  try { storage.setItem(menuKey(shelf), JSON.stringify(shown)); } catch (e) { /* only the numbers in Settings are missing */ }
}
if (typeof module !== 'undefined') module.exports = { menuGroups, menuCounts, unknownViews, viewName, emptyText, menuHtml, shelfLink, askedView, placesHtml, keptMenu, keepMenu };
