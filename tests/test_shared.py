"""Several readers on one Amazon account: nothing is read or shown about how far anybody is, because Amazon does not say whose it is."""
import unittest
from unittest import mock
from files import readers
from shelves import accounts, collections_, connect, counts, db, marks, places, returns, shelf
from test_places import Amazon, Base


class Shared(Base):
    def setUp(self):
        super().setUp(); (self.data / 'device.json').write_text('{}')
        self.shelf([('A', [('a1', 'bought+'), ('a2', 'loan')])]); self.mark(A=readers('ann'))
        self.write('series.json', {'exported': 'x', 'total': 2, 'standalone': [], 'series': [{'k': 'A', 't': 'A', 'au': '', 'books': [{'a': 'a1', 't': 'a1', 'p': 1, 'd': '2026-01-01', 'st': 'O'}, {'a': 'a2', 't': 'a2', 'p': 2, 'd': '2026-01-02', 'st': 'A'}], 'pos': {}, 'hi': 2, 'n': 2}]})
        self.write('devices.json', {'own': list(self.own.values()), 'devmap': {}})
        places.keep(self.data, 'ann', {'a2': [['2026-12-01', 5], ['2026-12-22', 90]]})

    def share(self, on=True): db.write(self.data, 'options', {'shared': on})
    def page(self): shelf.run(self.data); return db.table(self.data, 'pages')['ann']['series'][0]

    def test_no_place_is_asked_for_and_none_is_shown(self):
        kindle = Amazon({'a2': 95}); go = lambda: places.update(self.data, lambda f: kindle, True, log=lambda *a: None, pause=0)
        self.assertIn('at', self.page()['books'][1]); self.share(); (self.data / places.BROKEN).write_text('old')
        self.assertEqual((go(), kindle.asked), (0, [])); self.assertFalse((self.data / places.BROKEN).exists())
        self.assertFalse([b for b in self.page()['books'] if 'at' in b])
        self.share(False); self.assertIn('at', self.page()['books'][1]); go(); self.assertTrue(kindle.asked)   # nothing was thrown away

    def test_amazons_read_marks_count_for_nobody(self):
        self.assertEqual(self.page()['books'][0].get('read'), 1); self.share()
        s = self.page(); self.assertFalse([b for b in s['books'] if b.get('read')]); self.assertFalse(s.get('rt')); self.assertFalse(s.get('readn'))

    def test_the_sensor_for_what_is_being_read_has_no_value(self):
        self.share(); self.page(); self.assertEqual([(r['read_lately'], r['read_lately_titles']) for r in counts.state(self.data)['readers']], [(None, [])] * 2)

    def test_a_book_is_returned_without_looking_where_anybody_is(self):
        self.share(); returns.keep_places(self.data, 'a2', mock.Mock(side_effect=OSError('must not be asked')), print)

    def test_only_the_first_account_is_used_and_the_other_sign_in_goes(self):
        (self.data / 'device-ben.json').write_text('{}'); accounts.note(self.data, 'ann', True); accounts.note(self.data, 'ben', False, 'gone'); db.put(self.data, 'their_collections', {'ben': {'ids': {'Ann': 'x'}}})
        self.share(); self.assertEqual((list(places.apps(self.data)), list(accounts.load(self.data)), counts.state(self.data)['sign_in_problem']), (['ann'], ['ann'], []))
        self.command('rebuild'); self.assertFalse((self.data / 'device-ben.json').exists()); self.assertTrue((self.data / 'device.json').exists()); self.assertFalse(collections_.load(self.data, 'ben')['ids'])
        with self.assertRaises(ValueError): connect.order(self.data, 'ben', 'start')
        connect.order(self.data, 'ann', 'start')
        self.share(False); self.assertEqual(list(accounts.load(self.data)), ['ann'])   # has to connect again, and is not shown as connected

    def test_books_on_any_of_somebodys_devices_count(self):
        marks.give_device(self.data, 'PHONE', 'ben'); marks.give_device(self.data, 'IPAD', 'ann')
        self.own['a1']['dev'] = ['PHONE', 'IPAD']; self.own['a2']['dev'] = ['KINDLEOFBEN']; self.write('devices.json', {'own': list(self.own.values()), 'devmap': {}})
        self.assertEqual([(b.get('sd'), b.get('md')) for b in self.page()['books']], [(1, 1), (1, None)])

    def test_with_one_reader_there_is_nobody_to_share_with(self):
        self.share(); marks.leave(self.data, 'ben'); self.assertFalse(accounts.shared(self.data))


if __name__ == '__main__': unittest.main()
