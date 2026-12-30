"""When Amazon's page of a series cannot be read, an announced book must not be called out."""
import unittest
from unittest import mock
from files import Case
from shelves import amazon, mail_changes, sync

LAST = {'count': 5, 'pre': [], 'items': []}
GOOD = {'count': 6, 'pre': [{'num': '6', 'date': 'June 18, 2027'}], 'items': [{'num': '6', 'asin': 'SIX', 'title': 'Six'}]}


def one(st, n, nextb=None, coming=None): return {'series': [{'t': 'Wild', 'have': 5, 'hi': 5, 'n': n, 'out': int(st == 'next'), 'st': st, 'nextb': nextb, 'coming': coming, 'books': [{'a': 'A'}]}], 'standalone': []}


class Unread(Case):
    def read_page(self, *answers):
        with mock.patch.object(amazon, 'series_page', side_effect=answers), mock.patch.object(amazon, 'PAUSE', 0), mock.patch.object(sync, 'log') as log:
            done = sync.ask_series_pages(self.data, None, {'series': [{'id': 'S'}]})
        return done, self.read('series_pages')['S'], ' '.join(str(c.args[0]) for c in log.call_args_list)

    def test_what_the_page_said_before_stays(self):
        for bad in (OSError('HTTP Error 500'), {'count': 0, 'pre': [], 'items': []}):
            self.write('series_pages', {'S': LAST})
            _, page, log = self.read_page(bad, bad)
            self.assertEqual(page, LAST); self.assertIn('series page S not read', log); self.assertIn('not read this time: 1', log)

    def test_it_is_tried_again(self):
        self.assertEqual(self.read_page(OSError('x'), GOOD)[:2], (1, GOOD))

    def test_a_page_never_read_is_kept_as_failed(self):
        self.assertIn('error', self.read_page(OSError('x'), OSError('x'))[1])

    def test_only_the_page_makes_a_book_out(self):
        before = one('caught', 5)
        blind, seen = sync.changes(before, one('next', 6, {'num': 6})), sync.changes(before, one('next', 6, {'num': 6, 'asin': 'SIX'}))
        self.assertEqual([(len(c['next_book_out']), len(c['next_book_listed'])) for c in (blind, seen)], [(0, 1), (1, 0)])
        (heading, rows), = mail_changes.collect(blind, {})[1]
        self.assertEqual(heading, 'Next book listed'); self.assertNotIn('Out now', rows[0]['label'])

    def test_it_is_announced_once_the_page_can_be_read(self):
        c = sync.changes(one('next', 6, {'num': 6}), one('caught', 6, None, {'num': 6, 'date': 'June 18, 2027'}))
        self.assertEqual((c['next_book_out'], c['announced'][0]['date']), ([], 'June 18, 2027'))


if __name__ == '__main__': unittest.main()
