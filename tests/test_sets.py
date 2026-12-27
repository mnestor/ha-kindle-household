"""Several books in one: which places of the series they fill, the series a loose one stands for, and what Amazon has after it."""
import io, unittest
from contextlib import redirect_stdout
from unittest import mock
from files import Case, readers
from shelves import amazon, db, enrich, hardcover, marks, sets, shelf, sync


def book(a, title, **kw): return {'a': a, 't': title, 'st': 'P', 'd': '2026-01-01', 'au': 'An Author', **kw}


class Titles(unittest.TestCase):
    def test_the_books_a_title_names(self):
        for title, held in {'X: Books 1-3': (1, 3), 'X, Books 4 – 6: Box Set 2': (4, 6), 'X Vol 1-5': (1, 5), 'X: Book 1-3 (X 1)': (1, 3), 'X Books 1 through 5': (1, 5), 'X: Volumes 0-4': (0, 4),
                            'X: Books 1 and 2': (1, 2), 'X Complete Collection: Missions 1-16': (1, 16), 'X: Book 3': None, 'Codes 2020-2023': None, 'X Books 5-2': None, 'X: Books 1 and 7': None}.items():
            self.assertEqual(sets.span(title), held, title)

    def test_the_whole_series_is_not_part_of_one(self):
        for title in ('X: The Complete Series', 'X Complete Series Boxed Set', 'X - Complete Trilogy: A Tale', 'X Complete Box Set', 'X Box Set: The Complete 10-Book SciFi Series', 'The Complete Ann Lee Cozy Mysteries'): self.assertTrue(sets.whole(title), title)
        for title in ('The Complete First Series in One', 'The Complete Guide to Wiring', 'X: The Complete Short Stories', 'X Omnibus', 'X: Books 1-3'): self.assertFalse(sets.whole(title), title)

    def test_how_many_are_inside_from_the_title_or_the_description(self):
        for title, text, n in (('X Box Set: The Complete 10-Book Series', '', 10), ('X', 'The complete five-book X series.', 5), ('X', 'Get it all - all 8 books - today', 8), ('X', 'All three books in the trilogy', 3),
                               ('X', 'A 5-in-1 boxed set!', 5), ('X', 'includes the first three volumes of X', 3), ('X', 'By the author of 40 books', None), ('X', None, None)): self.assertEqual(sets.count(title, text), n, (title, text))

    def test_the_series_a_loose_one_stands_for(self):
        for title, name in {'Star Road - The Complete Series: An Adventure': 'Star Road', 'Star Road Box Set: The Complete 10-Book Series': 'Star Road', 'The Road Series (Books 1-3)': 'The Road Series', 'Road, Books 1 - 3: One, Two': 'Road',
                            'Agent Lee Super Boxset: A Thriller': 'Agent Lee', 'Fallen Omnibus (Books 1-3 and prequel)': 'Fallen', 'Quad - Box Set (Books 1 - 4): One, Two': 'Quad'}.items(): self.assertEqual(sets.stands_for(title), name, title)
        for title in ('Her Words: A Mystery Boxset', 'Low Carb Box Set 190+ Recipes', 'The Complete Guide to Wiring', 'The Complete Series', 'A Plain Book', 'Tales Collection', 'Diets: One: 3 Book Box Set'): self.assertIsNone(sets.stands_for(title), title)


class Numbers(Case):
    def made(self, standalone=(), books=(), title='Road', n=5, id='BSERIES001', **tables):
        self.write('library', {'exported': 'x', 'total': 1, 'standalone': list(standalone), 'series': [{'id': id, 't': title, 'au': 'An Author', 'n': n, 'books': list(books)}] if books else []})
        self.write('devices', {'own': [], 'devmap': {}})
        for name, rows in tables.items(): self.write(name, rows)
        with redirect_stdout(io.StringIO()): doc = sync.draw(self.data)
        self.alone = [b['a'] for b in doc['standalone']]
        return {s['t']: s for s in doc['series']}

    def test_a_range_in_the_title_beats_the_place_amazon_gives_the_set(self):
        s = self.made(books=[book('B', 'Road The Complete Series: Books 1-3', p='5')])['Road']
        self.assertEqual((sorted(s['pos']), s['hi'], s['n'], s['gaps'], s['st']), (['1', '2', '3'], 3, 4, [], 'next'))   # place 5 is the set, no story

    def test_in_a_series_of_sets_the_numbers_are_the_sets(self):
        for title in ('Road Boxed Sets', 'Road Bundles', 'Road Collection', 'Road - Bundled'):
            s = self.made(books=[book('B', 'Road Box Set One: Books 1-7', p='1')], title=title, n=3)[title]; self.assertEqual((s['pos'], s['n']), ({'1': 'P'}, 3), title)

    def both(self, of_sets, held, **kw):
        self.write('library', {'exported': 'x', 'total': 2, 'standalone': [], 'series': [
            {'id': 'STORIES', 't': 'The Starsea Cycle', 'au': 'An Author', 'n': 10, 'books': [book('F', 'The Chosen: Book Four', p='4')]},
            {'id': 'SETS', 't': of_sets, 'au': kw.pop('au', 'An Author'), 'n': 3, 'books': [book(a, t, p=str(i)) for i, (a, t) in enumerate(held, 1)]}]})
        self.write('devices', {'own': [], 'devmap': {}})
        with redirect_stdout(io.StringIO()): return {s['t']: s for s in sync.draw(self.data)['series']}

    def test_a_set_from_a_series_of_sets_fills_the_series_of_its_stories(self):
        for of_sets, title in (('Starsea Collections', 'Starsea Collection: Books 1-3'), ('Box Sets by An Author', 'Sets (The Starsea Cycle Books 1-3)')):
            got = self.both(of_sets, [('S', title)]); s = got['The Starsea Cycle']
            self.assertEqual((list(got), sorted(s['pos']), s['gaps'], s['hi'], s['n'], s['st']), (['The Starsea Cycle'], ['1', '2', '3', '4'], [], 4, 10, 'next'), of_sets)

    def test_but_not_one_that_does_not_say_which_books_nor_one_of_another_author_or_name(self):
        got = self.both('Starsea Collections', [('S', 'Starsea Collection: Books 1-3'), ('T', 'Starsea Collection Two')])
        self.assertEqual((got['The Starsea Cycle']['have'], [b['a'] for b in got['Starsea Collections']['books']]), (4, ['T']))
        for of_sets, kw in (('Starsea Collections', {'au': 'Someone Else'}), ('Star Collections', {}), ('Road Collections', {})):
            got = self.both(of_sets, [('S', 'Collection: Books 1-3')], **kw); self.assertEqual((got['The Starsea Cycle']['have'], len(got)), (1, 2), of_sets)

    def test_the_complete_series_covers_all_of_it(self):
        s = self.made(books=[book('B', 'Road: The Complete Series')])['Road']
        self.assertEqual((s['have'], s['hi'], s['unnum'], s['st'], s['books'][0]['r']), (5, 5, 0, 'caught', [1, 5]))

    def test_but_no_more_than_it_says(self):
        s = self.made(books=[book('B', 'Road: The Complete Series')], synopses={'B': {'text': 'The complete four-book series.'}})['Road']
        self.assertEqual((s['hi'], s['n'], s['st']), (4, 5, 'next'))

    def test_a_loose_one_becomes_its_own_series_with_all_that_was_said_about_it(self):
        marks.change(self.data, 'ann', {'B': readers('ann', status='finished', note='good')})
        s = self.made([book('B', 'Road - The Complete Series: A Tale'), book('C', 'Alone')], synopses={'B': {'text': 'The complete five-book Road series.'}})['Road']
        self.assertEqual((s['k'], s['have'], s['n'], s['st'], s['made'], self.alone), ('B', 5, 5, 'caught', 1, ['C']))
        page = self.page_of('ann'); self.assertEqual([(x['k'], x['by']) for x in page['series']], [('B', ['ann'])]); self.assertEqual(marks.state(self.data, 'ann')['overrides'][page['series'][0]['k']]['note'], 'good')

    def test_a_part_of_a_series_does_not_say_how_long_it_is(self):
        s = self.made([book('B', 'Road: Books 1-3')])['Road']; self.assertEqual((s['hi'], s['n'], s['st']), (3, None, 'unknown'))

    def test_two_of_one_series_come_together_and_the_first_one_names_it(self):
        s = self.made([book('B2', 'Road: Vol 1-5', d='2020-01-01'), book('B1', 'Road: Book 1-3')])['Road']; self.assertEqual((s['k'], len(s['books']), s['have']), ('B2', 2, 5))

    def test_it_joins_a_series_of_that_name_only_by_the_same_author(self):
        s = self.made([book('L', 'Road Omnibus (Books 1-3)')], [book('M', 'Four', p='4')])['Road']; self.assertEqual((s['k'], s['have'], s['gaps']), ('BSERIES001', 4, []))
        s = self.made([book('L', 'Road Omnibus (Books 1-3)', au='Someone Else')], [book('M', 'Four', p='4')])['Road']; self.assertEqual((s['have'], self.alone), (1, ['L']))

    def test_a_reader_says_it_better(self):
        marks.change(self.data, 'ann', {'B': {'in': {'s': 'The Road', 'n': [2, 4]}}, 'C': {'in': {'s': 'The Road', 'n': 1}}})
        s = self.made([book('B', 'Road: Books 1-3'), book('C', 'One')])['The Road']; self.assertEqual((sorted(s['pos']), s['gaps'], self.alone), (['1', '2', '3', '4'], [], []))
        for bad in ([3, 1], [1], [1, 2, 3], ['1', '2'], [1, 5000], [1.5, 3], [True, 3]):
            with self.assertRaises(ValueError, msg=str(bad)): marks.change(self.data, 'ann', {'B': {'in': {'s': 'X', 'n': bad}}})

    def test_a_set_amazon_marks_as_read_means_its_books(self):
        s = {'hi': 3, 'books': [{'a': 'B', 'r': [1, 3], 'p': None, 'read': 1}]}; self.assertEqual(shelf.read_through(s), (3, 3))

    def test_the_series_behind_it_says_what_is_new(self):
        behind = {'B': {'first': 'ONE', 'n': 5, 'held': 5}}
        page = {'count': 7, 'pre': [{'num': '7', 'date': 'January 5, 2027', 'asin': 'SEVEN'}], 'items': [{'num': '6', 'asin': 'SIX', 'title': 'Six'}, {'num': '7', 'asin': 'SEVEN', 'title': 'Seven'}]}
        s = self.made([book('B', 'Road: The Complete Series')], series_behind=behind, book_series={'ONE': {'series': 'REAL'}}, series_pages={'REAL': page})['Road']
        self.assertEqual((s['k'], s['sid'], s['have'], s['n'], s['st'], s['nextb']['asin'], s['coming']['num']), ('B', 'REAL', 5, 7, 'next', 'SIX', 7))

    def test_the_set_itself_on_the_page_of_the_series_is_no_new_book(self):
        page = {'count': 6, 'pre': [], 'items': [{'num': '6', 'asin': 'B', 'title': 'Road: The Complete Series'}]}
        s = self.made([book('B', 'Road: The Complete Series')], series_behind={'B': {'first': 'ONE', 'n': 5, 'held': 5}}, book_series={'ONE': {'series': 'REAL'}}, series_pages={'REAL': page})['Road']
        self.assertEqual((s['n'], s['st']), (5, 'caught'))

    def test_without_amazons_page_the_count_is_hardcovers(self):
        s = self.made([book('B', 'Road: Books 1-3')], series_behind={'B': {'first': None, 'n': 4, 'held': 4}})['Road']; self.assertEqual((s['n'], s['st']), (4, 'next'))

    def test_the_next_book_after_a_set_stays_the_next(self):
        s = self.made(books=[book('B', 'Road: Books 1-3')], n=8)['Road']; self.assertEqual((s['hi'], s['n'], s['st']), (3, 8, 'next'))

    def test_what_was_in_the_library_already_is_not_a_new_series(self):
        before = {'series': [], 'standalone': [{'a': 'B'}]}
        now = lambda a: {'series': [{'t': 'Road', 'have': 5, 'n': 5, 'st': 'caught', 'books': [{'a': a}]}], 'standalone': []}
        self.assertEqual(sync.changes(before, now('B'))['new_series'], []); self.assertEqual(len(sync.changes(before, now('N'))['new_series']), 1)


class Behind(Case):
    """Against a stand-in for Hardcover, answering as its documentation says."""
    def setUp(self):
        super().setUp(); self.asked = []
        self.write('series', {'series': [{'k': 'B', 't': 'Road Series', 'au': 'An Author; Another', 'made': 1, 'books': [{'a': 'B', 't': 'Road'}]}, {'k': 'S', 't': 'Known', 'books': [{'a': 'K', 't': 'K'}]}], 'standalone': []})

    def hardcover(self, editions=(), hits=(), today=()):
        def ask(query, variables):
            self.asked.append(query.split('(')[0].split()[1])
            if 'editions(' in query: return {'editions': list(editions)}
            if 'search(' in query: return {'search': {'ids': [i for i, _ in hits], 'results': {'hits': [{'document': d} for _, d in hits]}}}
            return {'book_series': [{'series_id': 7, 'position': p, 'book': {'title': f'{p}', 'release_date': d, 'default_ebook_edition': a and {'asin': a}}} for p, d, a in today]}
        with mock.patch.object(hardcover, 'ask', ask): enrich.behind(self.data, log=lambda *a: None)
        return self.read('series_behind')

    BOOKS = [(1, '2020-01-01', None), (2, '2021-01-01', 'TWO'), (2.5, '2021-06-01', 'HALF'), (3, '2022-01-01', 'THREE'), (4, '2999-01-01', 'FOUR'), (5, None, None)]

    def test_by_the_book_itself(self):
        got = self.hardcover([{'asin': 'B', 'book': {'id': 1, 'book_series': [{'featured': True, 'series': {'id': 9, 'name': 'Road Box Sets'}}, {'series': {'id': 7, 'name': 'Road'}}]}}], today=self.BOOKS)
        self.assertEqual({k: (v['first'], v['n'], v['held']) for k, v in got.items()}, {'B': ('TWO', 3, 3)}); self.assertNotIn('Series', self.asked)

    def test_else_by_name_and_author(self):
        hits = [(5, {'name': 'Road', 'author_name': 'Someone Else'}), (6, {'name': 'Road Trip', 'author_name': 'An Author'}), ('7', {'name': 'Road', 'author_name': 'An Author'})]
        self.assertEqual(self.hardcover(hits=hits, today=self.BOOKS)['B']['first'], 'TWO')

    def test_what_is_not_found_is_not_asked_again_every_week(self):
        self.assertIsNone(self.hardcover()['B']['first']); self.asked.clear(); self.hardcover(); self.assertNotIn('Series', self.asked)

    def test_what_a_complete_one_held_stays_when_a_book_comes_out(self):
        self.write('series_behind', {'B': {'id': 7, 'first': 'TWO', 'n': 2, 'held': 2, 'at': '2026-01-01'}}); got = self.hardcover(today=self.BOOKS)['B']; self.assertEqual((got['n'], got['held']), (3, 2))

    def test_amazon_is_asked_for_its_series_page_once_and_then_weekly(self):
        self.write('series_behind', {'B': {'first': 'ONE', 'n': 5, 'held': 5}, 'GONE': {'first': 'X'}}); seen = []
        with mock.patch.multiple(amazon, book_series_id=lambda s, a: seen.append(a) or 'REAL', series_page=lambda s, i: seen.append(i) or {'count': 6, 'pre': []}, PAUSE=0):
            sync.follow(self.data, 'signed in'); self.assertEqual((seen, self.read('series_pages')['REAL']['count']), (['ONE', 'REAL'], 6))
            sync.follow(self.data, 'signed in'); self.assertEqual(len(seen), 2)
            with redirect_stdout(io.StringIO()): sync.ask_series_pages(self.data, None, {'series': []})
            self.assertEqual(seen[2:], ['REAL'])


if __name__ == '__main__': unittest.main()
