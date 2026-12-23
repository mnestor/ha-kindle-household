"""Where everybody is in their books: which are asked about, what is kept, and how a location becomes a percentage."""
import base64, datetime, json, struct, subprocess, unittest, urllib.error
from files import Case, readers
from shelves import amazon as az, db, marks, places as pl, shelf


def sidecar(pos):
    rec = b'BPAR' + struct.pack('>14I', 56, 0xffffffff, pos, 57005, 1, 0xffffffff, 127, 1, 2, 3, 4, 5, 0, 0)
    return b'CR!X'.ljust(32, b'\0') + bytes(28) + b'BPARMOBI' + bytes(8) + struct.pack('>H', 1) + struct.pack('>II', 86, 0) + rec


class Amazon:
    def __init__(self, at=None, pages=None): self.at, self.pages, self.asked, self.read, self.fail = at or {}, pages or {}, [], [], None
    def place(self, asin):
        self.asked.append(asin)
        if self.fail: raise self.fail
        return self.at.get(asin)
    def length(self, asin): self.read.append(asin); return self.pages.get(asin)


class Base(Case):
    def setUp(self):
        super().setUp(); self.own = {}
        self.day = datetime.date(2026, 12, 23)

    def shelf(self, series=(), books=()):
        """series: (key, [(asin, state)]); state: loan, bought, back (returned), or any of these + '+' for read."""
        def item(a, s): self.own[a] = {'a': a, 't': a, 'dev': [], 'ot': 'Purchase' if s.startswith('bought') else 'Ku', 'st': 'Revoked' if s.startswith('back') else 'Active', 'rs': 'READ' if s.endswith('+') else 'UNKNOWN'}
        doc = {'series': [{'k': k, 't': k, 'books': [{'a': a, 'p': n + 1, 'd': f'2026-01-{n + 1:02}'} for n, (a, _) in enumerate(bs)]} for k, bs in series], 'standalone': [{'a': a, 't': a, 'd': '2026-01-01'} for a, _ in books]}
        for a, s in [b for _, bs in series for b in bs] + list(books): item(a, s)
        for f in ('ann.min.json', 'ben.min.json'): self.write(f, doc)
        self.write('devices.json', {'own': list(self.own.values())})

    def mark(self, **changes): marks.change(self.data, 'ann', changes)
    def go(self, amazon, full=False, person='ann'): amazon.asked.clear(); amazon.read.clear(); return pl.run(self.data, person, amazon, full, self.day, log=lambda *a: None, pause=0)
    def shown(self, person='ann'): return pl.shown(self.data, person)


class Places(Base):
    def test_reads_the_place_from_the_answer(self):
        self.assertEqual(az.location(sidecar(11714)), 79)   # what the Kindle showed for it
        self.assertEqual([az.location(b) for b in (sidecar(0xffffffff), sidecar(0), b'', b'BPAR')], [None] * 4)

    def test_reads_the_page_count(self):
        self.assertEqual(az.pages('<span>Print length</span> <b>:</b> <span> 1,125 pages</span>'), 1125); self.assertIsNone(az.pages('<p>200 pages of fun</p>'))

    def test_asks_only_about_anns_books_that_are_being_read(self):
        self.shelf([('A', [('a1', 'loan'), ('a2', 'back')]), ('S', [('s1', 'loan')]), ('B', [('b1', 'loan')]), ('D', [('d1', 'loan')]), ('H', [('h1', 'loan')]), ('F', [('f1', 'loan')]), ('U', [('u1', 'loan')])],
                   [('x1', 'bought'), ('x2', 'loan+')])
        self.mark(A=readers('ann'), S=readers('ben'), B=readers('ann', 'ben'), D=readers('ann', **{'status': 'dropped'}), H=readers('ann', **{'hidden': True}), F=readers('ann', **{'status': 'finished'}), x1=readers('ann'), x2=readers('ann'))
        amazon = Amazon(); self.go(amazon); self.assertEqual(set(amazon.asked), {'a1', 'b1'})
        self.go(amazon, full=True); self.assertEqual(set(amazon.asked), {'a1', 'b1', 'x1'})

    def test_a_paused_series_keeps_the_place_of_a_returned_book(self):
        self.shelf([('P', [('p1', 'back+'), ('p2', 'back'), ('p3', 'back')])]); self.mark(P=readers('ann', **{'status': 'paused'}))
        amazon = Amazon({'p3': 500}); self.go(amazon, full=True); self.assertIn('p3', amazon.asked); self.assertNotIn('p2', amazon.asked)
        self.assertEqual(self.shown()['p3']['l'], 500)

    def test_a_place_amazon_forgets_or_moves_back_stays_in_the_history(self):
        self.shelf([('A', [('a1', 'loan')])]); self.mark(A=readers('ann'))
        amazon = Amazon({'a1': 100}); self.go(amazon); self.assertEqual(self.shown()['a1'], {'l': 100})   # nobody knows since when
        self.day += datetime.timedelta(1); amazon.at['a1'] = 900; self.go(amazon); self.assertEqual(self.shown()['a1'], {'l': 900, 'd': '2026-12-24'})
        amazon.at['a1'] = 950; self.go(amazon)
        self.day += datetime.timedelta(1); amazon.at = {}; self.go(amazon); self.assertEqual(self.shown()['a1'], {'l': 950, 'd': '2026-12-24'})
        amazon.at['a1'] = 3; self.go(amazon)
        self.assertEqual(pl.load(self.data, 'ann')['a1'], [['2026-12-23', 100], ['2026-12-24', 950], ['2026-12-25', 3]])

    def test_a_finished_book_of_the_series_tells_how_long_a_page_is(self):
        self.shelf([('A', [('a1', 'back+'), ('a2', 'back+'), ('a3', 'back+'), ('a4', 'loan')]), ('B', [('b1', 'loan')])]); self.mark(A=readers('ann'), B=readers('ann'))
        amazon = Amazon({'a1': 9999, 'a2': 6000, 'a3': 6200, 'a4': 3050, 'b1': 1340}, {'a2': 500, 'a3': 500, 'a4': 500, 'b1': 200})
        self.go(amazon)
        self.assertNotIn('a1', amazon.asked)   # two are enough
        self.assertEqual((self.shown()['a4']['pc'], self.shown()['a4'].get('sure')), (50, 1))
        self.assertEqual((self.shown()['b1']['pc'], self.shown()['b1'].get('sure')), (55, None))
        self.go(amazon); self.assertEqual((set(amazon.asked), amazon.read), ({'a4', 'b1'}, []))   # the rest is known

    def test_without_a_page_count_there_is_only_a_location_and_never_more_than_all_of_it(self):
        self.shelf([('A', [('a1', 'loan')])], [('x1', 'loan')]); self.mark(A=readers('ann'), x1=readers('ann'))
        self.go(Amazon({'a1': 700, 'x1': 9000}, {'x1': 100}))
        self.assertEqual(self.shown(), {'a1': {'l': 700}, 'x1': {'l': 9000, 'pc': 99}})

    def test_only_so_many_book_pages_a_run(self):
        self.shelf(books=[(f'x{i:02}', 'loan') for i in range(pl.PAGES + 5)]); self.mark(**{f'x{i:02}': readers('ann') for i in range(pl.PAGES + 5)})
        amazon = Amazon({a: 500 for a in self.own}); self.go(amazon); self.assertEqual(len(amazon.read), pl.PAGES)
        self.go(amazon); self.assertEqual(len(amazon.read), 5)

    def test_trouble_is_noted_and_keeps_what_was_there(self):
        self.shelf([('A', [('a1', 'loan')])]); self.mark(A=readers('ann')); (self.data / 'device.json').write_text('{}')
        amazon = Amazon({'a1': 100}); self.assertEqual(pl.update(self.data, lambda file: amazon, False, log=lambda *a: None, pause=0), 0)
        amazon.fail = urllib.error.HTTPError('u', 403, 'no', {}, None); self.assertEqual(pl.update(self.data, lambda file: amazon, False, log=lambda *a: None, pause=0), 1)
        self.assertTrue((self.data / pl.BROKEN).exists()); self.assertEqual(self.shown()['a1']['l'], 100)
        amazon.fail = None; pl.update(self.data, lambda file: amazon, False, log=lambda *a: None, pause=0); self.assertFalse((self.data / pl.BROKEN).exists())

    def test_everybody_has_their_own_place_in_a_shared_book(self):
        self.shelf([('A', [('a1', 'loan')])]); self.mark(A=readers('ann', 'ben'))
        self.go(Amazon({'a1': 100})); self.go(Amazon({'a1': 900}), person='ben')
        self.assertEqual((self.shown()['a1'], self.shown('ben')['a1']), ({'l': 100}, {'l': 900}))

    def test_the_other_account_is_asked_about_their_own_books(self):
        self.shelf([('A', [('a1', 'loan+'), ('a2', 'loan')]), ('M', [('m1', 'loan')]), ('S', [('s1', 'loan+')])], [('x1', 'bought')]); self.own['x1']['ot'] = 'Sharing'
        self.write('devices.json', {'own': list(self.own.values())})
        self.mark(A=readers('ann', 'ben'), M=readers('ann'), S=readers('ben'), x1=readers('ben'))
        bens = Amazon(); self.go(bens, person='ben'); self.assertEqual(set(bens.asked), {'a1', 'a2'})   # the flag on a1 may be Ann's; s1 is Ben's alone
        self.go(bens, full=True, person='ben'); self.assertEqual(set(bens.asked), {'a1', 'a2', 'x1'})

    def test_only_who_has_an_app_is_asked_and_one_that_fails_does_not_stop_the_other(self):
        self.shelf([('A', [('a1', 'loan')])]); self.mark(A=readers('ann', 'ben'))
        anns, bens = Amazon({'a1': 100}), Amazon({'a1': 900}); go = lambda: pl.update(self.data, lambda f: bens if 'ben' in f.name else anns, True, log=lambda *a: None, pause=0)
        (self.data / 'device.json').write_text('{}'); self.assertEqual((go(), bens.asked), (0, []))
        (self.data / 'device-ben.json').write_text('{}'); anns.fail = OSError('no'); self.assertEqual(go(), 1)
        self.assertEqual(self.shown('ben')['a1']['l'], 900); self.assertIn('ann', (self.data / pl.BROKEN).read_text()); self.assertNotIn('ben', (self.data / pl.BROKEN).read_text())

    def test_a_book_the_account_may_not_see_does_not_cost_it_the_otbens(self):
        self.shelf(books=[(f'x{i}', 'loan') for i in range(9)]); self.mark(**{f'x{i}': readers('ann') for i in range(9)})
        class Picky(Amazon):
            def place(self, asin):
                super().place(asin)
                if asin not in self.at: raise urllib.error.HTTPError('u', 403, 'no', {}, None)
                return self.at[asin]
        some = Picky({'x3': 10, 'x8': 20}); self.go(some); self.assertEqual((len(some.asked), set(self.shown())), (9, {'x3', 'x8'}))
        none = Picky()
        with self.assertRaises(urllib.error.HTTPError): self.go(none)
        self.assertEqual(len(none.asked), pl.REFUSALS)   # it is the sign-in then

    def test_a_place_of_ones_own_counts_more_than_the_read_flag(self):
        self.shelf([('A', [('a1', 'back+'), ('a2', 'back+'), ('a3', 'back+')])]); self.mark(A=readers('ann', 'ben'))
        books = [{'a': a, 't': a, 'p': n, 'st': 'R', 'd': '2026-01-01'} for n, a in enumerate(('a1', 'a2', 'a3'), 1)]
        self.write('series.json', {'exported': 'x', 'total': 3, 'series': [{'k': 'A', 't': 'A', 'au': 'X', 'hi': 3, 'books': books}], 'standalone': []})
        self.write('devices.json', {'own': list(self.own.values()), 'devmap': {}})
        made = lambda: (shelf.run(self.data), {p: d['series'][0] for p, d in db.table(self.data, 'pages').items()})[1]
        self.assertEqual(made()['ben']['rt'], 3)
        pl.keep(self.data, 'ben', {'a2': [['2026-12-23', 1000]]}); db.put(self.data, 'page_counts', {'a2': {'n': 300, 'at': 'x'}})
        bens = made()['ben']; self.assertEqual((bens['books'][1].get('read'), bens['books'][1]['at']['l'], bens.get('rt')), (None, 1000, 3))
        self.assertEqual(made()['ann']['books'][1]['read'], 1); self.assertNotIn('at', made()['ann']['books'][1])

    def test_every_book_is_looked_at_once_a_week(self):
        self.shelf(books=[('x1', 'bought')]); self.mark(x1=readers('ann'))
        amazon = Amazon({'x1': 5}); self.assertTrue(pl.due(self.data, 'ann', self.day)); self.go(amazon, full=True); self.assertFalse(pl.due(self.data, 'ann', self.day))
        self.assertTrue(pl.due(self.data, 'ann', self.day + datetime.timedelta(7)))

    def test_signs_as_the_registered_app_without_writing_the_key_down(self):
        pem = subprocess.run(['openssl', 'genrsa', '2048'], capture_output=True, check=True).stdout
        head = az.signed({'adp_token': 'tok', 'device_private_key': pem.decode()}, '/x?y=1'); sig, at = head['x-adp-signature'].split(':', 1)
        (self.data / 'k').write_bytes(pem); (self.data / 's').write_bytes(base64.b64decode(sig))
        subprocess.run(['openssl', 'rsa', '-in', str(self.data / 'k'), '-pubout', '-out', str(self.data / 'p')], capture_output=True, check=True)
        subprocess.run(['openssl', 'dgst', '-sha256', '-verify', str(self.data / 'p'), '-signature', str(self.data / 's')], input=f'GET\n/x?y=1\n{at}\n\ntok'.encode(), capture_output=True, check=True)


if __name__ == '__main__':
    unittest.main()
