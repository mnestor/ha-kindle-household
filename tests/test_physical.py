"""Printed books: found on Hardcover, added, on the shelves like the Kindle ones, and what their series has coming."""
import datetime, io, json
from contextlib import redirect_stdout
from unittest import mock
from files import Case
from shelves import app, db, enrich, hardcover, marks, physical, shelf, sync


def hc(i, title, series=None, pos=None, **kw):
    return {'id': i, 'title': title, 'slug': f'b{i}', 'description': '<p>A tale.</p>', 'compilation': False, 'release_date': '2019-05-01',
            'image': {'url': f'https://assets.hardcover.app/{i}.jpg'}, 'contributions': [{'contribution': None, 'author': {'name': 'An Author'}}, {'contribution': 'Illustrator', 'author': {'name': 'A Painter'}}],
            'book_series': [{'position': pos, 'featured': True, 'series': {'id': series, 'name': f'Series {series}'}}] if series else [], **kw}


def kindle(a, title, **kw): return {'a': a, 't': title, 'st': 'P', 'd': '2026-01-01', 'au': 'An Author', **kw}


class Found(Case):
    def test_a_book_is_shown_by_its_title_author_and_place_in_its_series(self):
        self.assertEqual(physical.found(hc(5, 'Two', series=9, pos=2)), {'id': 5, 't': 'Two', 'au': 'An Author', 's': 'Series 9', 'sid': 9, 'p': 2, 'slug': 'b5',
                                                                         'img': 'https://assets.hardcover.app/5.jpg', 'year': '2019', 'sy': 'A tale.'})
        alone = physical.found(hc(6, 'Alone', image={'url': 'https://elsewhere.example/x.jpg'}))
        self.assertEqual((alone['s'], alone['sid'], alone['p'], alone['img']), (None, None, None, None))   # a picture from anywhere else the page may not show

    def test_a_search_leaves_out_collections(self):
        books = {1: hc(1, 'One'), 2: hc(2, 'Box', compilation=True)}
        def ask(query, variables):
            if 'search(' in query: return {'search': {'ids': ['2', '1', '3']}}
            return {'books': [books[i] for i in variables['ids'] if i in books]}
        with mock.patch.object(hardcover, 'ask', ask): self.assertEqual([b['id'] for b in physical.search('one')], [1])


class Adding(Case):
    def setUp(self):
        super().setUp()
        db.write(self.data, 'physical_found', {'at': 1, 'q': 'two', 'books': [physical.found(hc(5, 'Two', series=9, pos=2)), physical.found(hc(6, 'Alone'))]})

    def test_only_what_the_last_search_found_can_be_added(self):
        for wrong in (7, '5', True, None): self.assertRaises(ValueError, physical.add, self.data, wrong)
        self.assertEqual(physical.books(self.data), {})

    def test_an_added_book_is_kept_goes_on_the_shelf_of_who_added_it_and_its_series_is_looked_up(self):
        shown = physical.add(self.data, 5, 'ann')
        self.assertEqual([(b['id'], b['s'], b['p']) for b in shown['books']], [(5, 'Series 9', 2)])
        self.assertNotIn('sy', physical.books(self.data)['5'])
        self.assertEqual(db.table(self.data, 'synopses')['hc-5']['text'], 'A tale.')
        self.assertEqual(marks.readers(self.data), {'hcs-9': ['ann']})
        self.assertTrue(json.loads(marks.asked(self.data, marks.LOOKUP))['behind'])
        physical.add(self.data, 6, 'ben'); self.assertEqual(marks.readers(self.data)['hc-6'], ['ben'])

    def test_a_book_that_joins_a_series_somebody_reads_adds_nobody(self):
        marks.change(self.data, 'ben', {'hcs-9': {'by:ben': True}}, themselves=True)
        physical.add(self.data, 5, 'ann'); self.assertEqual(marks.readers(self.data), {'hcs-9': ['ben']})

    def test_taking_one_off(self):
        physical.add(self.data, 5)
        self.assertRaises(ValueError, physical.remove, self.data, 6)
        self.assertEqual(physical.remove(self.data, 5)['books'], []); self.assertTrue(marks.asked(self.data, marks.REBUILD))

    def test_a_search_is_asked_of_the_app_which_has_the_token(self):
        for wrong in ('', '   ', 5, 'x' * 201): self.assertRaises(ValueError, physical.ask_search, self.data, wrong)
        physical.ask_search(self.data, '  the road  '); self.assertEqual(json.loads(marks.asked(self.data, marks.LOOKUP))['q'], 'the road')
        with mock.patch.object(app.App, 'has_account', lambda s: False):
            started = []; a = app.App(self.data, start=lambda cmd: started.append(cmd[-1]) or mock.Mock(poll=lambda: None))
            a.step(); self.assertNotIn('lookup', started)   # asked before the app started: not again
            physical.ask_search(self.data, 'again'); a.step(); self.assertIn('lookup', started)

    def test_the_lookup_answers_the_search(self):
        physical.ask_search(self.data, 'two'); at = json.loads(marks.asked(self.data, marks.LOOKUP))['at']
        with mock.patch.object(hardcover, 'sign_in', lambda d: True), mock.patch.object(physical, 'search', lambda q: [physical.found(hc(8, q.title()))]):
            physical.lookup(self.data, log=lambda *a: None)
        self.assertEqual(physical.shown(self.data)['found'], {'at': at, 'q': 'two', 'books': [physical.found(hc(8, 'Two'))]})
        with mock.patch.object(hardcover, 'sign_in', lambda d: False): physical.lookup(self.data)
        self.assertIn('Hardcover token', physical.shown(self.data)['found']['error'])


class OnTheShelf(Case):
    def draw(self, printed, series=(), standalone=()):
        self.write('library', {'exported': 'x', 'total': 1, 'standalone': list(standalone), 'series': list(series)})
        self.write('devices', {'own': [], 'devmap': {}})
        for id, b in printed.items(): db.put(self.data, 'physical', {str(id): {**physical.found(b), 'd': '2026-02-01'}})
        with redirect_stdout(io.StringIO()): doc = sync.draw(self.data)
        return {s['t']: s for s in doc['series']}, doc['standalone']

    def test_a_printed_book_joins_the_kindle_series_of_that_name(self):
        got, _ = self.draw({5: hc(5, 'Two', series=9, pos=2)}, series=[{'id': 'BSERIES001', 't': 'Series 9', 'au': 'An Author', 'n': 3, 'books': [kindle('K1', 'One', p='1')]}])
        s = got['Series 9']
        self.assertEqual((s['k'], sorted(s['pos']), s['hi'], s['n'], s['st']), ('BSERIES001', ['1', '2'], 2, 3, 'next'))
        self.assertEqual([b for b in s['books'] if b['a'] == 'hc-5'][0]['ph'], 1)

    def test_a_series_only_in_print_is_a_row_of_its_own(self):
        got, alone = self.draw({5: hc(5, 'Two', series=9, pos=2), 6: hc(6, 'Alone')})
        s = got['Series 9']
        self.assertEqual((s['k'], s['pos'], s['made'], s['gaps']), ('hcs-9', {'2': 'P'}, 1, [1]))
        self.assertEqual([(b['a'], b['ph']) for b in alone], [('hc-6', 1)])
        page = db.table(self.data, 'pages')['ann']
        self.assertEqual(page['dead']['hc-6'], 'b6')   # opens on Hardcover
        self.assertEqual(page['series'][0]['cv'], {'2': 'https://assets.hardcover.app/5.jpg'})

    def test_what_hardcover_says_comes_next(self):
        self.draw({5: hc(5, 'Two', series=9, pos=2)})
        later = (datetime.date.today() + datetime.timedelta(days=30)).isoformat()
        rows = [(1, '2019-01-01'), (2, '2020-01-01'), (3, '2021-01-01'), (4, later), (5, 'soon')]
        def ask(query, variables):
            if 'editions(' in query: return {'editions': []}
            return {'book_series': [{'series_id': 9, 'position': p, 'book': {'title': f'{p}', 'release_date': d, 'default_ebook_edition': None}} for p, d in rows]}
        with mock.patch.object(hardcover, 'ask', ask): enrich.behind(self.data, log=lambda *a: None, only_printed=True)
        self.assertEqual(db.table(self.data, 'series_behind')['hcs-9'] | {'at': None}, {'id': 9, 'first': None, 'n': 3, 'held': 3, 'at': None, 'pre': {'4': later}})
        with redirect_stdout(io.StringIO()): s = {s['t']: s for s in sync.draw(self.data)['series']}['Series 9']
        self.assertEqual((s['n'], s['st'], s['coming']['num']), (3, 'next', 4))
        with mock.patch.object(hardcover, 'ask', lambda q, v: self.fail('asked again')): enrich.behind(self.data, log=lambda *a: None, only_printed=True)

    def test_a_printed_book_is_never_looked_up_at_amazon(self):
        from shelves import covers
        cache = covers.crawl(self.data, ['hc-5'], {}, 'covers', field='img', find=None, describe=None, broken='x', name='covers', limit=5, log=print)
        self.assertEqual(cache, {})


from test_web import ANN, Web


class Api(Web):
    def setUp(self): super().setUp(); marks.set_person(self.data, 'ann', user='u-ann')

    def test_a_search_is_asked_for_and_a_found_book_added_from_the_page(self):
        code, doc = self.call('POST', '/api/physical', {'find': 'two'})
        self.assertEqual((code, doc['books'], doc['asked']), (200, [], json.loads(marks.asked(self.data, marks.LOOKUP))['at']))
        db.write(self.data, 'physical_found', {'at': doc['asked'], 'q': 'two', 'books': [physical.found(hc(5, 'Two', series=9, pos=2))]})
        self.assertEqual(self.call('GET', '/api/physical')[1]['found']['books'][0]['id'], 5)
        self.assertEqual([b['id'] for b in self.call('POST', '/api/physical', {'add': 5})[1]['books']], [5])
        self.assertEqual(marks.readers(self.data), {'hcs-9': ['ann']})
        self.assertEqual(self.call('POST', '/api/physical', {'remove': 5})[1]['books'], [])
        for wrong in ({}, {'find': 'x', 'add': 5}, {'other': 1}, {'add': 'x'}): self.assertEqual(self.call('POST', '/api/physical', wrong)[0], 400, wrong)
