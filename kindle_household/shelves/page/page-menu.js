// The menu: every view of a shelf with how many rows it has. pages.py puts this file into the page;
// tests/page-menu.test.js runs it in node. What a view shows is decided in page-items.js.

// second: the reader whose devices Amazon tells apart, or undefined with one reader. other: the name of whoever is not `me`.
function menuGroups({ me, second, other }) {
  const views = list => list.filter(Boolean).map(([id, name]) => ({ id, name }));
  return [
    { name: '', views: views([['all', 'Reading'], ['next', 'Next book is out'], ['borrow', 'Borrowed now'], second && me === second.id && ['kindle', `On ${second.name}’s devices now`], ['caught', 'Caught up'],
      ['soon', 'Next one announced'], ['started', 'Only book 1 so far'], ['gaps', 'Missing books']]) },
    { name: 'To sort', views: views([['unfiled', 'Unfiled'], ['recs', 'You might like']]) },
    { name: 'Put away', views: views([['paused', 'Paused'], ['finished', 'Finished'], ['dropped', 'Dropped'], ['hidden', 'Hidden']]) },
    ...(second ? [{ name: `With ${other}`, views: views([['shared', `${other} reads too`], ['notmine', `Marked ${other}’s`]]) }] : []),
    { name: 'Library', views: views([['single', 'Single books'], ['stats', 'Stats']]) },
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

const emptyText = (id, other) => ({ next: 'No next book is out right now.', borrow: 'Nothing is borrowed right now.', kindle: 'None of these are on a device right now.', caught: 'You are not caught up with any series right now.',
  soon: 'No next book is announced.', started: 'No series here has only its first book.', gaps: 'No series here skips a book.',
  unfiled: 'Everything is filed. New series and books show up here after the weekly sync.', recs: 'No suggestions yet. They are made after the weekly sync, from the series filed as yours.', norecs: 'Nothing is dismissed. “Not for me” under a suggestion puts it here.',
  paused: 'Nothing is paused.', finished: 'Nothing is marked finished.', dropped: 'Nothing is dropped.', hidden: 'Nothing is hidden.', shared: `Nothing here is also read by ${other}.`, notmine: `Nothing here is marked ${other}’s only.`,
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
const placesHtml = (readers, { shelf, viewer }, esc) => readers.length < 2 ? '' : readers.map(r => `<a href="${shelfLink({ shelf: r.id, viewer })}"${r.id === shelf ? ' aria-current="page"' : ''}>${r.id === viewer ? 'My shelf' : esc(r.name) + '’s shelf'}</a>`).join('');

// Settings has no library to count, so it shows what the shelf showed last.
const menuKey = shelf => 'series-shelf-menu-' + shelf;
function keptMenu(storage, shelf) {
  try { return { n: {}, ...JSON.parse(storage.getItem(menuKey(shelf))) }; } catch (e) { return { n: {} }; }
}
function keepMenu(storage, shelf, shown) {
  try { storage.setItem(menuKey(shelf), JSON.stringify(shown)); } catch (e) { /* only the numbers in Settings are missing */ }
}
if (typeof module !== 'undefined') module.exports = { menuGroups, menuCounts, unknownViews, viewName, emptyText, menuHtml, shelfLink, askedView, placesHtml, keptMenu, keepMenu };
