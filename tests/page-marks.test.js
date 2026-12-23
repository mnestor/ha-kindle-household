// How a page keeps its marks: per shelf, server first, changes made offline sent later.
const test = require('node:test'), assert = require('node:assert');
const { createMarks } = require('../kindle_household/shelves/page/page-marks.js');

function storage() { const m = new Map(); return { getItem: k => m.has(k) ? m.get(k) : null, setItem: (k, v) => m.set(k, v), m }; }
// The API in miniature: one document per shelf, changed field by field.
function server() {
  const docs = { ann: { overrides: {}, settings: {} }, ben: { overrides: {}, settings: {} } };
  const s = { docs, up: true, sent: [], hold: null };
  s.send = async (shelf, body) => {
    if (!s.up) throw new Error('offline');
    if (body) {
      s.sent.push(structuredClone(body));
      if (s.hold) await s.hold;
      for (const [k, f] of Object.entries(body.changes || {})) for (const [n, v] of Object.entries(f)) {
        const o = docs[shelf].overrides[k] ||= {};
        if (v === null) delete o[n]; else o[n] = v;
        if (!Object.keys(o).length) delete docs[shelf].overrides[k];
      }
      Object.assign(docs[shelf].settings, body.settings || {});
    }
    return structuredClone(docs[shelf]);
  };
  return s;
}
const page = (shelf, s, st) => createMarks({ shelf, storage: st, send: b => s.send(shelf, b) });

test("one shelf's marks never reach the other in a shared browser", async () => {
  const s = server(), st = storage();
  const ann = page('ann', s, st); await ann.sync();
  ann.overrides.A1 = { status: 'dropped' }; await ann.save();
  const ben = page('ben', s, st);
  assert.deepEqual(ben.overrides, {});
  await ben.sync(); ben.overrides.A2 = { note: 'mine' }; await ben.save();
  assert.deepEqual(s.docs.ben.overrides, { A2: { note: 'mine' } });
});

test('the old storage key both shelves shared is ignored', async () => {
  const s = server(), st = storage();
  st.setItem('series-shelf-overrides-v1', JSON.stringify({ A1: { status: 'dropped' } }));
  const ben = page('ben', s, st); await ben.sync();
  assert.deepEqual([ben.overrides, s.docs.ben.overrides], [{}, {}]);
});

test('only what changed is sent, and cleared fields as null', async () => {
  const s = server(); s.docs.ann.overrides = { A1: { note: 'x', status: 'paused' }, A2: { rd: [1] } };
  const m = page('ann', s, storage()); await m.sync();
  delete m.overrides.A1.status; m.overrides.A2.rd = [1, 2]; await m.save();
  assert.deepEqual(s.sent, [{ changes: { A1: { status: null }, A2: { rd: [1, 2] } } }]);
});

test('changes made offline survive a reload and are sent later', async () => {
  const s = server(), st = storage(); s.docs.ann.overrides = { A1: { note: 'x' } };
  let m = page('ann', s, st); await m.sync();
  s.up = false; m.overrides.A2 = { status: 'finished' };
  await assert.rejects(m.save());
  s.up = true; s.docs.ann.overrides.A1.note = 'changed elsewhere';
  m = page('ann', s, st); assert.deepEqual(m.overrides.A2, { status: 'finished' });
  await m.sync();
  assert.deepEqual(s.docs.ann.overrides, { A1: { note: 'changed elsewhere' }, A2: { status: 'finished' } });
  assert.deepEqual(m.overrides, s.docs.ann.overrides);
});

test('a change made while a save is running is kept', async () => {
  const s = server(); let go; s.hold = new Promise(r => { go = r; });
  const m = page('ann', s, storage()); await m.sync();
  m.overrides.A1 = { note: 'first' }; const saving = m.save();
  m.overrides.A2 = { note: 'second' }; const again = m.save();
  go(); await Promise.all([saving, again]);
  assert.deepEqual(m.overrides, { A1: { note: 'first' }, A2: { note: 'second' } });
  assert.deepEqual(s.docs.ann.overrides, m.overrides);
});

test('nothing changed, nothing sent', async () => {
  const s = server(), m = page('ann', s, storage()); await m.sync(); await m.save();
  assert.deepEqual(s.sent, []);
});

test('nothing about another reader is ever sent, not even left over from an older version', async () => {
  const s = server(), st = storage(); s.docs.ann.overrides = { A1: { 'by:ben': true } };
  let m = page('ann', s, st); await m.sync(); s.up = false;
  m.overrides.A2 = { 'by:ben': true, 'by:ann': true }; delete m.overrides.A1; await assert.rejects(m.save());
  s.up = true; m = page('ann', s, st); await m.sync();
  assert.deepEqual(s.sent, [{ changes: { A2: { 'by:ann': true } } }]);
  assert.deepEqual(m.overrides, { A1: { 'by:ben': true }, A2: { 'by:ann': true } });
});
test('it knows whether anything is waiting to be sent', async () => {
  const s = server(), m = page('ann', s, storage()); await m.sync(); assert.equal(m.unsent, false);
  s.up = false; m.change({ A: { status: 'paused' } }); await assert.rejects(m.save()); assert.equal(m.unsent, true);
  s.up = true; await m.sync(); assert.equal(m.unsent, false);
});
