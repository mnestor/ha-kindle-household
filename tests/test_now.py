"""What the pages ask for: marks go to the Kindle in one batch once it has been quiet, new books at once."""
import time, unittest
from unittest import mock
from files import Case, readers
from shelves import amazon, marks, now as kn, sync as sy


class Now(Case):
    def setUp(self):
        super().setUp(); self.write('last-quick.json', {'new': 0})
        self.t = time.time(); self.did = []; self.rc = {}; self.later = {}

    def ask(self, name): marks.signal(self.data, name).write_text(str(int(self.t * 1e9)))

    def sleep(self, seconds):
        self.t += seconds
        for at in [a for a in sorted(self.later) if a <= self.t]: self.later.pop(at)()

    def do(self, step):
        self.did.append((step, round(self.t - self.start))); self.t += 5
        self.during = marks.kindle(self.data, self.t)
        return self.rc.get(step, 0)

    def go(self):
        self.start = self.t
        return kn.run(self.data, self.do, self.sleep, lambda: self.t)

    def status(self): return marks.kindle(self.data, self.t)

    def test_marks_wait_for_a_quiet_minute_and_go_in_one_batch(self):
        self.ask(marks.KINDLE); start = self.t
        for after in (40, 80, 120): self.later[start + after] = lambda: self.ask(marks.KINDLE)
        self.go()
        [(step, at)] = self.did
        self.assertEqual(step, 'collections'); self.assertTrue(180 <= at <= 185, at)
        self.assertEqual(self.during['state'], 'running'); self.assertEqual(self.status()['state'], 'done')

    def test_a_mark_made_during_the_run_gets_its_own(self):
        self.ask(marks.KINDLE); start = self.t; real = self.do
        def do(step):
            if len(self.did) == 0: self.ask(marks.KINDLE)
            return real(step)
        self.do = do; self.go()
        self.assertEqual([s for s, _ in self.did], ['collections'] * 2)

    def test_new_books_do_not_wait_and_take_the_marks_along(self):
        self.ask(marks.KINDLE); self.later[self.t + 10] = lambda: self.ask(marks.BOOKS)
        self.write('last-quick.json', {'new': 2})
        self.go()
        self.assertEqual([s for s, _ in self.did], ['sync', 'devices', 'covers', 'places', 'rebuild', 'collections']); self.assertLess(self.did[0][1], 15)
        self.assertEqual((self.status()['what'], self.status()['new']), ('books', 2))

    def test_failures_are_said_and_not_repeated(self):
        for step, rc, words in (('sync', 3, 'sign-in'), ('sync', 1, 'Amazon'), ('rebuild', 1, 'page'), ('collections', 1, 'collections')):
            with self.subTest(step, rc=rc):
                self.did, self.rc = [], {step: rc}; self.ask(marks.BOOKS); self.go()
                self.assertEqual(self.status()['state'], 'failed'); self.assertIn(words, self.status()['text'])
                n = len(self.did); self.go(); self.assertEqual(len(self.did), n)
                self.t += 1
        self.did, self.rc = [], {'covers': 1, 'places': 1}; self.ask(marks.BOOKS); self.go(); self.assertEqual(self.status()['state'], 'done')

    def test_collections_say_what_is_in_the_way(self):
        (self.data / 'collections-broken.txt').write_text('2026-12-23 Ann: NameTaken: The name is taken.\n'); self.rc = {'collections': 1}
        self.ask(marks.BOOKS); self.go(); self.assertEqual(self.status()['text'], 'The name is taken.')

    def test_a_return_goes_first_and_its_outcome_outlives_the_next_job(self):
        self.ask(marks.KINDLE); marks.ask_return(self.data, 'B000000001', False); self.assertTrue(self.status()['returning'])
        real = self.do
        def do(step):
            if step == 'return': self.write('last-return.json', {'asin': 'B000000001', 'ok': True, 'ask': False, 'text': 'Returned X.'})
            return real(step)
        self.do = do; self.go()
        self.assertEqual([s for s, _ in self.did], ['return', 'rebuild', 'collections'])
        self.assertEqual((self.status()['returning'], self.status()['back']['text'], self.status()['state']), (False, 'Returned X.', 'done'))
        self.did = []; self.ask(marks.BOOKS); self.go(); self.assertNotIn('return', [s for s, _ in self.did])

    def test_a_return_that_fails_is_not_tried_again(self):
        self.write('last-return.json', {'asin': 'OLD', 'ok': True, 'ask': False, 'text': 'Returned OLD.'})
        marks.ask_return(self.data, 'B000000001', False); self.rc = {'return': 1}; self.go(); self.go()
        self.assertEqual([s for s, _ in self.did], ['return']); self.assertFalse(self.status()['back']['ok']); self.assertNotIn('OLD', self.status()['back']['text'])

    def test_status_before_the_server_starts_and_after_it_died(self):
        self.assertEqual(self.status()['state'], 'idle')
        self.ask(marks.KINDLE); self.assertEqual(self.status()['state'], 'waiting')
        self.go(); self.ask(marks.BOOKS); self.assertEqual((self.status()['state'], self.status()['what']), ('waiting', 'books'))
        kn.say(self.data, self.t, state='running', what='marks'); self.t += 3600
        self.assertEqual(self.status()['state'], 'failed')


class Asks(Case):
    def test_only_marks_that_move_a_book_ask_for_it(self):
        asked = marks.signal(self.data, marks.KINDLE)
        for fields, asks in (({'note': 'x'}, False), ({'rd': [1]}, False), ({'by:ann': True}, True), ({'by:ann': None}, True), ({'status': 'paused'}, True), ({'hidden': True}, True), ({'hidden': None}, True)):
            asked.unlink(missing_ok=True); marks.change(self.data, 'ann', {'A': fields})
            self.assertEqual(asked.exists(), asks, fields)


def node(asin, series=None): return {'asin': asin, 'relationshipType': 'X', 'relationshipSubType': ['Purchase'], 'relationshipCreationDate': '1700000000000',
    'product': {'title': {'displayString': 'Title ' + asin}, 'bookSeries': {'singleBookView': {'series': {'title': series, 'position': '1', 'numberOfBooks': 3} if series else None}}}}
def group(sid, count): return {'series': [{'asin': sid}], 'acquiredCount': count}
def answer(sid, title, *asins): return {'meta': {'asin': sid, 'product': {'title': {'displayString': title}}}, 'books': [node(a, title) for a in asins]}


class Quick(Case):
    def setUp(self):
        super().setUp()
        self.lib = {'S1': ('One', ['a1']), 'S2': ('Two', ['b1'])}; self.single = ['c1']; self.asked = []; self.counts = True
        def library(s, csrf, grouped):
            if grouped: return [group(k, len(v[1]) if self.counts else 1) for k, v in self.lib.items()]
            return [node(a, t) for t, books in self.lib.values() for a in books] + [node(a) for a in self.single]
        def series_books(s, csrf, sid): self.asked.append(sid); return answer(sid, self.lib[sid][0], *self.lib[sid][1])
        def content(s, names):
            return {'own': [{'a': n['asin'], 't': n['asin'], 'ot': 'Purchase', 'rs': None, 'st': 'Active', 'd': 'January 1, 2026', 'dev': [], 'ex': [], 'col': {}} for n in library(0, 0, False)], 'devmap': {}, 'unknown_devices': []}
        class S:
            def __init__(self, *a): pass
            def save(self): pass
        for name, f in dict(library=library, series_books=series_books, content=content, Session=S, yourbooks_csrf=lambda s: 'x', PAUSE=0,
                            series_page=lambda s, sid: {'pre': []}, book_series_id=lambda s, a: None, product_genre=lambda s, a: {'g': None}).items():
            p = mock.patch.object(amazon, name, f); p.start(); self.addCleanup(p.stop)

    def sync(self, *args): self.asked.clear(); self.command('sync', *args); self.assertEqual(self.code, 0)

    def test_asks_only_about_series_that_changed(self):
        self.sync(); self.assertEqual(self.asked, ['S1', 'S2'])
        self.sync('--quick'); self.assertEqual(self.asked, [])
        self.lib['S2'][1].append('b2'); self.lib['S3'] = ('Three', ['d1']); self.single.append('c2')
        self.sync('--quick'); self.assertEqual(self.asked, ['S2', 'S3'])
        self.assertEqual(self.read('last-quick.json')['new'], 3)
        shelf = self.read('ann.min.json')
        self.assertEqual({s['t']: len(s['books']) for s in shelf['series']}, {'One': 1, 'Two': 2, 'Three': 1})

    def test_a_loan_that_came_back_counts_as_new(self):
        book = lambda st: ({'series': [], 'standalone': [{'a': 'a1', 'st': st}]}, {'own': [{'a': 'h1', 'ot': 'Sharing', 'st': 'Active'}, {'a': 'h2', 'ot': 'Sharing', 'st': 'Revoked'}]})
        self.assertEqual(sy.held_books(*book('A')) - sy.held_books(*book('R')), {'a1'}); self.assertEqual(sy.held_books(*book('R')), {'h1'})

    def test_a_book_the_series_count_leaves_out_is_still_seen(self):
        self.counts = False; self.sync(); self.lib['S1'][1].append('a2')
        self.sync('--quick'); self.assertEqual(self.asked, ['S1'])

    def test_the_weekly_mail_still_hears_of_books_fetched_in_between(self):
        self.sync(); weekly = self.read('last-sync.json')
        self.lib['S2'][1].append('b2'); self.sync('--quick'); self.assertEqual(self.read('last-sync.json'), weekly)
        self.sync(); self.assertEqual(self.read('changes.json')['new_titles'], 1)


if __name__ == '__main__':
    unittest.main()
