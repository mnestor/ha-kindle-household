"""The numbers in Home Assistant are those of the page: both work out what a series counts as, from the same made-up shelves."""
import datetime, json, random, subprocess, unittest
from files import APP, Case, readers
from shelves import accounts, counts, db, marks

PAGE = APP / 'shelves' / 'page'
JS = f"""const {{ seriesView }} = require({json.dumps(str(PAGE / 'page-view.js'))}), {{ bookView }} = require({json.dumps(str(PAGE / 'page-items.js'))});
const own = who => who.length > 1 ? 'both' : who[0] || '', date = d => d || '';
const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));
console.log(JSON.stringify(cases.map(([what, x, mark, who]) => what === 'series' ? seriesView(x, {{ mark, own: own(who), me: 'ann', other: 'Ben', shortDate: date, fmtDate: date }}).kind
  : bookView(x, {{ mark, own: own(who), read: false, me: 'ann', other: 'Ben' }}).kind)));"""


def some(r):
    hi, n = r.choice([None, 1, 2, 3, 5]), r.choice([None, 0, 2, 3, 4, 7])
    pos = {str(i): r.choice('APR') for i in range(1, (hi or 0) + 1) if i == hi or r.random() < .7}
    pre = {str(i): r.choice(['May 1, 2027', '2027-05-01']) for i in range((hi or 0) + 1, (n or 0) + 1) if r.random() < .5}
    s = {'k': 'S', 't': 'S', 'hi': hi, 'n': n, 'pos': pos, 'pre': pre, 'have': len(pos), 'st': r.choice(['next', 'caught', 'unknown', 'unnum', 'wait']), 'active': r.random() < .15, 'books': [{'a': 'B1'}]}
    if r.random() < .3: s['rt'] = r.choice([1, 2, 3])
    if r.random() < .3: s['coming'] = {'num': 9, 'date': 'May 1, 2027'}
    mark = {k: v for k, v in {'ignored': r.choice([None, None, None, True]), 'on': r.choice([None, None, 0, 1, 2, 5]), 'rd': r.choice([None, [1], [1, 2, 4], [3], [2.5]]), 'status': r.choice([None, None, None, 'finished', 'paused', 'dropped']), 'fin': r.choice([None, [1, 1], [2, 3], [5, 7]]), 'hidden': r.choice([None] * 6 + [True])}.items() if v is not None}
    return s, mark, r.choice([[], ['ann'], ['ann'], ['ann'], ['ben'], ['ann', 'ben']])


class Same(unittest.TestCase):
    def test_every_kind_as_on_the_page(self):
        r, cases = random.Random(7), []
        for _ in range(4000): s, mark, who = some(r); cases.append(['series', s, mark, who])
        for _ in range(200): _, mark, who = some(r); cases.append(['book', {'a': 'B', 'st': r.choice('AP')}, mark, who])
        page = json.loads(subprocess.run(['node', '-e', JS], input=json.dumps(cases), capture_output=True, text=True, check=True).stdout)
        here = [(counts.series_kind if what == 'series' else counts.book_kind)(x, mark, who, 'ann') for what, x, mark, who in cases]
        for case, a, b in zip(cases, here, page): self.assertEqual(a, b, case)
        self.assertGreaterEqual(len(set(page)), 12)   # the made-up ones do cover them


class State(Case):
    def test_the_whole_answer(self):
        s = lambda k, st, **more: {'k': k, 't': k, 'hi': 1, 'n': 2, 'have': 1, 'pos': {'1': st}, 'st': 'next', 'active': st == 'A', 'books': [{'a': k + '1', 't': k + ' one', 'p': 1, 'st': st}], **more}
        today = datetime.date(2026, 12, 23); reading = s('READ', 'A'); reading['books'][0]['at'] = {'l': 5, 'd': '2026-12-20'}
        doc = {'series': [reading, s('NEXT', 'P'), s('STOP', 'P'), s('NEW', 'P'), s('WAIT', 'P', coming={'num': 3, 'date': 'January 5, 2027', 'title': 'Soon', 'asin': 'B9'})], 'standalone': [{'a': 'X1', 't': 'Alone', 'st': 'A'}]}
        doc['series'][-1]['st'] = 'caught'
        self.write('ann.min.json', doc); self.write('devices.json', {'own': [{'a': a, 'ot': 'Ku', 'st': st, 'dev': []} for a, st in (('READ1', 'Active'), ('X1', 'Active'), ('OLD', 'Revoked'))]})
        marks.change(self.data, 'ann', {'READ': readers('ann'), 'NEXT': readers('ann'), 'WAIT': readers('ann', status='finished', fin=[2, 3]), 'STOP': readers('ann', status='paused'), 'X1': readers('ann')})
        db.write(self.data, 'library', {'total': 9}); accounts.note(self.data, 'ben', False, 'gone'); got = counts.state(self.data, today); [ann] = got['readers']
        self.assertEqual({k: ann[k] for k in ('borrowed', 'next_out', 'paused', 'unfiled', 'read_lately', 'read_lately_titles', 'finished')}, {'borrowed': 2, 'next_out': 1, 'paused': 1, 'unfiled': 1, 'read_lately': 1, 'read_lately_titles': ['READ one'], 'finished': 1})
        self.assertEqual((ann['next_release'], got['loans'], got['titles'], got['sign_in_problem']), ('2027-01-05', 2, 9, ['Ben: gone']))


if __name__ == '__main__': unittest.main()
