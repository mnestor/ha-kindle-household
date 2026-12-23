// The full-screen cards: which item is next, and what a swipe means. pages.py puts this file into the page;
// tests/page-sort.test.js runs it in node. page-sorter.js draws it.

// isOpen(key): still to be filed. Asked each time, because another device can file something in the meantime.
// limit: how far back() goes; no further than Undo, or it could not take the change back.
// Filing uses step(), which leaves out what is filed; looking through a list uses go() and stay().
function createQueue(keys, isOpen, limit = 20, at = 0) {
  let past = [];
  const skipped = new Set();
  return {
    get key() { return keys[at]; },
    get place() { return at + 1; },
    get total() { return keys.length; },
    get skipped() { return [...skipped].filter(isOpen); },
    get canGoBack() { return past.length > 0; },
    go(by) { at = Math.min(keys.length, Math.max(0, at + by)); },
    stay() { past = [...past, { at, changed: true }].slice(-limit); },
    step(changed) {
      past = [...past, { at, changed }].slice(-limit);
      if (!changed) skipped.add(keys[at]);
      do at++; while (at < keys.length && !isOpen(keys[at]));
    },
    back() {
      const last = past.pop();
      if (!last) return null;
      at = last.at; skipped.delete(keys[at]);
      return { changed: last.changed };
    },
  };
}

// 'left', 'right', 'up', 'down' or null. Far enough, or a quick flick; clearly in one direction.
function swipeSide({ dx, dy, ms, width }) {
  const across = Math.abs(dx), along = Math.abs(dy), way = Math.max(across, along);
  if (way < width / 4 && !(way >= 30 && way / ms > 0.5)) return null;
  if (across > along * 1.5) return dx > 0 ? 'right' : 'left';
  return along > across * 1.5 ? (dy < 0 ? 'up' : 'down') : null;
}
if (typeof module !== 'undefined') module.exports = { createQueue, swipeSide };
