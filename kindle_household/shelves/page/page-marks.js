// A shelf page's marks: what the server has, plus changes not sent yet. Both are kept in the browser,
// so changes made without a connection go out on the next visit. Who else reads something is only ever read from here:
// the server refuses it, and with it everything sent along.
// pages.py puts this file into the page; tests/page-marks.test.js runs it in node.
function createMarks({ shelf, storage, send }) {
  const KEY = 'shelves-marks-v3:' + shelf;   // per shelf: one shared key once copied marks between the two
  const copy = o => JSON.parse(JSON.stringify(o));
  let base = {}, overrides = {}, queue = Promise.resolve();

  try {
    const d = JSON.parse(storage.getItem(KEY));
    if (d) { base = d.base || {}; overrides = d.overrides || {}; }
  } catch (e) { /* no storage, or not ours */ }
  function remember() { try { storage.setItem(KEY, JSON.stringify({ base, overrides })); } catch (e) { /* private window */ } }

  function diff(from, to) {
    const out = {};
    for (const k of new Set([...Object.keys(from), ...Object.keys(to)])) {
      const a = from[k] || {}, b = to[k] || {};
      for (const f of new Set([...Object.keys(a), ...Object.keys(b)])) {
        if (JSON.stringify(a[f]) !== JSON.stringify(b[f])) (out[k] ||= {})[f] = b[f] ?? null;
      }
    }
    return out;
  }
  function apply(changes, to) {
    for (const [k, fields] of Object.entries(changes)) {
      const o = to[k] ||= {};
      for (const [f, v] of Object.entries(fields)) { if (v === null) delete o[f]; else o[f] = v; }
      if (!Object.keys(o).length) delete to[k];
    }
    return to;
  }
  async function exchange(body) {
    const before = copy(overrides);
    const doc = await send(body);
    const since = diff(before, overrides);   // made while the request was out
    base = doc.overrides || {};
    overrides = apply(since, copy(base));
    remember();
  }
  // One request at a time, so an older answer cannot land on top of a newer one.
  function next(work) { const p = queue.then(work); queue = p.catch(() => {}); return p; }
  const others = f => f.startsWith('by:') && f !== 'by:' + shelf;
  const pending = () => Object.fromEntries(Object.entries(diff(base, overrides)).map(([k, fields]) => [k, Object.fromEntries(Object.entries(fields).filter(([f]) => !others(f)))]).filter(([, fields]) => Object.keys(fields).length));
  const body = () => { const changes = pending(); return Object.keys(changes).length ? { changes } : null; };

  return {
    get overrides() { return overrides; },
    get unsent() { return !!body(); },
    // {key: {field: value or null to clear}}. Returns the changes that undo it. Call save() after.
    change(changes) {
      const undo = {};
      for (const [k, fields] of Object.entries(changes)) {
        undo[k] = {};
        for (const f of Object.keys(fields)) undo[k][f] = (overrides[k] || {})[f] ?? null;
      }
      apply(copy(changes), overrides);
      return undo;
    },
    sync: () => next(() => exchange(body())),
    save() { remember(); return next(() => { const b = body(); return b ? exchange(b) : undefined; }); },
  };
}
if (typeof module !== 'undefined') module.exports = { createMarks };
