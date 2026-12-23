"""Grouping the library into series: books a reader placed in one, and what counts as borrowed."""
import io, unittest
from contextlib import redirect_stdout
from unittest import mock
from files import Case, readers
from shelves import cli, marks, pages, series


def book(a, title, **kw): return {'a': a, 't': title, 'st': 'P', 'd': '2026-01-01', **kw}


class Process(Case):
    def process(self, standalone=(), books=(), own=()):
        books = list(books) or [book('M1', 'First', p='1')]
        self.write('kindle.json', {'exported': '2026-12-16', 'total': 2, 'standalone': list(standalone),
                                   'series': [{'id': 'BSERIES001', 't': "Starship's Mage", 'au': 'Glynn Stewart', 'n': 5, 'books': books}]})
        self.write('devices.json', {'own': list(own), 'devmap': {}})
        with redirect_stdout(io.StringIO()): doc = series.run(self.data)
        return {s['t']: s for s in doc['series']}, [b['a'] for b in doc['standalone']]

    def place(self, asin, series, number=None): marks.change(self.data, 'ann', {asin: {'in': {'s': series, 'n': number}}})

    def test_a_placed_book_joins_the_series_with_its_number(self):
        self.place('S1', "starship's mage ", 3)
        series, alone = self.process([book('S1', 'Voice of Mars', au='Glynn Stewart'), book('S2', 'Alone', au='X')])
        s = series["Starship's Mage"]
        self.assertEqual((s['k'], [b['a'] for b in s['books']], s['pos'], s['gaps']), ('BSERIES001', ['M1', 'S1'], {'1': 'P', '3': 'P'}, [2]))
        self.assertEqual([b.get('pl') for b in s['books']], [None, 1])
        self.assertEqual(alone, ['S2'])

    def test_a_new_name_makes_a_series_and_several_books_can_share_it(self):
        self.place('S1', 'Emma Frost', 1); self.place('S2', 'Emma Frost')
        series, alone = self.process([book('S1', 'One', au='Willow Rose'), book('S2', 'Two: Book 2', au='Willow Rose'), book('S1', 'One', au='Willow Rose', d='2020-01-01')])
        s = series['Emma Frost']
        self.assertEqual((s['k'], s['au'], [(b['a'], b['p']) for b in s['books']], alone), ('ttl-emma-frost', 'Willow Rose', [('S1', 1), ('S2', 2)], []))

    def test_a_book_known_only_from_bens_account_can_be_placed(self):
        self.place('H1', 'Theirs', 1)
        series, _ = self.process(own=[{'a': 'H1', 't': 'Cats &amp; Dogs', 'ot': 'Sharing', 'rs': '', 'd': 'December 15, 2026', 'dev': []}])
        self.assertEqual([(b['t'], b['d'], b['st']) for b in series['Theirs']['books']], [('Cats & Dogs', '2026-12-15', 'O')])

    def test_only_kindle_unlimited_loans_count_as_borrowed(self):
        item = lambda a, ot: {'a': a, 't': 'x', 'ot': ot, 'rs': '', 'd': '', 'dev': []}
        series, _ = self.process(books=[book(a, a, p=str(i), st='A') for i, a in enumerate(('LOAN', 'SHARED', 'AUDIO'), 1)],
                                 own=[item('LOAN', 'Ku'), item('SHARED', 'Sharing')])
        s = series["Starship's Mage"]
        self.assertEqual((s['pos'], s['active']), ({'1': 'A', '2': 'O', '3': 'O'}, True))

    def test_a_loan_given_back_since_the_last_sync_is_not_borrowed(self):
        own = lambda a, st: {'a': a, 't': 'x', 'ot': 'Ku', 'st': st, 'rs': '', 'd': '', 'dev': []}
        series, _ = self.process(books=[book(a, a, p=str(i), st='A') for i, a in enumerate(('HELD', 'BACK', 'TWICE'), 1)], own=[own('HELD', 'Active'), own('BACK', 'Revoked'), own('TWICE', 'Revoked'), own('TWICE', 'Active')])
        self.assertEqual({b['a']: b['st'] for s in series.values() for b in s['books']}, {'HELD': 'A', 'BACK': 'R', 'TWICE': 'A'})

    def test_a_series_without_a_loan_is_not_borrowed(self):
        series, _ = self.process(books=[book('SHARED', 'x', p='1', st='A')], own=[{'a': 'SHARED', 't': 'x', 'ot': 'Sharing', 'rs': '', 'd': '', 'dev': []}])
        self.assertFalse(series["Starship's Mage"]['active'])


class Marks(Case):
    def test_a_placement_is_shared_and_can_be_taken_back(self):
        marks.change(self.data, 'ann', {'S1': {'in': {'s': 'X', 'n': 2.5}}})
        self.assertEqual(marks.state(self.data, 'ben')['overrides'], {'S1': {'in': {'s': 'X', 'n': 2.5}}})
        self.assertEqual(marks.placements(self.data), {'S1': {'s': 'X', 'n': 2.5}})
        marks.change(self.data, 'ben', {'S1': {'in': None}})
        self.assertEqual(marks.placements(self.data), {})

    def test_a_bad_placement_is_refused(self):
        for bad in ('X', {}, {'s': ' ', 'n': 1}, {'s': 'X'}, {'s': 'X', 'n': '1'}, {'s': 'X', 'n': -1}, {'s': 'X', 'n': 1, 'z': 1}, {'s': 'X' * 201, 'n': 1}):
            with self.assertRaises(ValueError, msg=str(bad)): marks.change(self.data, 'ann', {'S1': {'in': bad}})

    def test_only_a_placement_asks_for_new_pages(self):
        asked = marks.signal(self.data, marks.REBUILD)
        marks.change(self.data, 'ann', {'S1': readers('ann')})
        self.assertFalse(asked.exists())
        marks.change(self.data, 'ann', {'S1': {'in': {'s': 'X', 'n': 1}}}); first = asked.read_text()
        marks.change(self.data, 'ann', {'S1': {'in': None}})
        self.assertNotEqual(asked.read_text(), first)


class RebuildOnMark(Case):
    def test_it_runs_again_for_a_mark_set_meanwhile_and_then_stops(self):
        marks.ask(self.data, marks.REBUILD); runs = []
        def overtaken(data):
            runs.append(data)
            if len(runs) == 1: marks.ask(self.data, marks.REBUILD)
        with mock.patch.object(pages, 'rebuild', overtaken), mock.patch.object(cli.time, 'sleep'): self.command('rebuild', '--asked')
        self.assertEqual(len(runs), 2)


if __name__ == '__main__': unittest.main()
