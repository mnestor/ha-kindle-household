// The last changes made on a shelf page, for Undo. pages.py puts this file into the page;
// tests/page-undo.test.js runs it in node.
function createUndo(limit) {
  let changes = [];
  return {
    get size() { return changes.length; },
    push(change) { changes = [...changes, change].slice(-limit); },
    pop: () => changes.pop(),
  };
}
if (typeof module !== 'undefined') module.exports = { createUndo };
