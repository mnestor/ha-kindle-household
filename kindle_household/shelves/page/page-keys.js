// Which key does what on a shelf page. pages.py puts this file into the page; tests/page-keys.test.js runs it in node.
// The marks are the names "Select several" uses (page-bulk.js).
const MARK_KEYS = { b: 'both', u: 'notmine', f: 'finished', d: 'dropped', p: 'paused', h: 'hide' };
// The letter of each reader: the first one in their name that does nothing else. -> {letter: {name, mark}}
function readerKeys(readers, me) {
  const taken = new Set([...Object.keys(MARK_KEYS), ...'gncz']), out = {};
  readers.forEach((r, i) => {
    const k = [...r.name.toLowerCase()].find(c => /\p{L}/u.test(c) && !taken.has(c)) || String(i + 1);
    taken.add(k); out[k] = { name: r.name, mark: r.id === me ? 'mine' : 'theirs' };
  });
  return out;
}
// letters: from readerKeys().
function keyAction({ key, metaKey, ctrlKey, altKey, repeat }, { typing, letters }) {
  if (typing || metaKey || ctrlKey || altKey) return null;
  if (key === 'ArrowDown' || key === 'ArrowUp') return { move: key === 'ArrowDown' ? 1 : -1 };
  if (repeat) return null;   // a marked row often leaves the list; the next one must not get the mark too
  const k = key.toLowerCase();
  if (Object.hasOwn(letters, k)) return { mark: letters[k].mark };
  if (k === 'b' && Object.keys(letters).length < 2) return null;
  if (Object.hasOwn(MARK_KEYS, k)) return { mark: MARK_KEYS[k] };
  return { g: { field: 'genre' }, n: { field: 'note' }, c: { field: 'stop' }, '?': { help: true }, '/': { search: true }, z: { undo: true } }[k] || null;
}
// Home Assistant shows this page in a frame and has single keys of its own. They go to whoever has the focus,
// and a click on its sidebar leaves that there.
function takeKeys(win) {
  const take = () => { try { if (win.parent !== win && win.parent.document.hasFocus() && !win.document.hasFocus()) win.focus(); } catch (e) { /* a frame on another site: a click gives the keys */ } };
  take(); win.addEventListener('load', take);
  win.document.documentElement.addEventListener('mouseenter', take);
}
if (typeof module !== 'undefined') module.exports = { keyAction, readerKeys, takeKeys };
