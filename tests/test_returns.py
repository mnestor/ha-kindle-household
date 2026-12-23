"""Giving a borrowed book back: the right loan, its place kept first, and only called done when Amazon's list agrees."""
import json, unittest, urllib.error, urllib.parse
from unittest import mock
from files import Case, readers
from shelves import amazon as az, collections_ as kc, marks, places as pl, returns as rt


class Amazon:
    def __init__(self, **loans): self.loans, self.sent, self.keeps, self.says, self.lost = loans, [], 0, True, False
    def get(self, path, headers=None): return path, 'var csrfToken = "tok"'
    def post(self, path, body, headers, tries=3):
        form = dict(urllib.parse.parse_qsl(body))
        if 'activity' in form:
            assert json.loads(form['activityInput'])['itemStatusList'] == ['Active']
            items = [{'asin': a, 'title': 'Title ' + a, 'originType': 'Ku', **({'lendingId': i} if i else {})} for a, i in self.loans.items()]
            return json.dumps({'success': True, 'GetContentOwnershipData': {'items': items, 'numberOfItems': len(items)}})
        assert path == '/hz/mycd/ajax' and tries == 1
        [(name, args)] = json.loads(form['data'])['param'].items(); self.sent.append((name, args))
        if not self.says: return json.dumps({name: {'success': False}})
        if not self.keeps: self.loans = {a: i for a, i in self.loans.items() if i != args['returnLoanID']}
        if self.lost: raise TimeoutError('no answer')
        return json.dumps({name: {'success': True}})


class Returns(Case):
    def setUp(self):
        super().setUp()
        for m, name in ((az, 'CHANGE_PAUSE'), (az, 'PAUSE'), (rt, 'WAIT')): p = mock.patch.object(m, name, 0); p.start(); self.addCleanup(p.stop)
        self.at = {'B1': 4948}; self.asked = []
        self.write('devices.json', {'own': [{'a': a, 't': 'Title ' + a, 'ot': 'Ku', 'st': 'Active', 'rs': None, 'dev': [], 'col': {'c1': 'Ann'}} for a in ('B1', 'B2')]})
        for n in ('ann', 'ben'): self.write(f'{n}.min.json', {'series': [{'k': 'S', 't': 'S', 'books': [{'a': 'B1'}]}, {'k': 'H', 't': 'H', 'books': [{'a': 'B2'}]}], 'standalone': []})
        marks.change(self.data, 'ann', {'S': readers('ann'), 'H': readers('ben')})
        self.before = marks.asked(self.data, marks.KINDLE)

    def place(self, file, asin):
        self.asked.append((file.name, asin))
        if isinstance(self.at, Exception): raise self.at
        return self.at.get(asin)

    def give(self, amazon, asin='B1', sure=False):
        marks.ask_return(self.data, asin, sure)
        rt.run(self.data, amazon, self.place, log=lambda *a: None)
        return self.read('last-return.json')

    def state(self, asin): return next(i['st'] for i in self.read('devices.json')['own'] if i['a'] == asin)

    def test_gives_back_that_loan_and_keeps_its_place(self):
        amazon = Amazon(B1='L1', B2='L2'); got = self.give(amazon)
        self.assertEqual(amazon.sent, [('ReturnKULoan', {'returnLoanID': 'L1'})]); self.assertTrue(got['ok']); self.assertIn('Title B1', got['text'])
        self.assertEqual((self.state('B1'), self.state('B2')), ('Revoked', 'Active'))
        self.assertEqual(pl.load(self.data, 'ann')['B1'][-1][1], 4948)

    def test_a_returned_book_is_put_back_in_its_collection(self):
        self.write('collections.json', {'ids': {'Ann': 'c1'}, 'refused': [], 'weekly': True})
        self.give(Amazon(B1='L1'))
        self.assertTrue(marks.asked(self.data, marks.KINDLE) > self.before)
        items = self.read('devices.json')['own']; saved = self.read('collections.json')
        self.assertEqual(kc.compare(items, {'B1': {'Ann'}, 'B2': {'Ann'}}, saved['ids'], back=saved['back']), [('add', 'Ann', 'B1')])

    def test_a_book_in_none_of_the_collections_asks_for_nothing(self):
        for saved in (None, {'ids': {'Ann': 'other'}}):
            if saved: self.write('collections.json', saved)
            self.assertTrue(self.give(Amazon(B1='L1'))['ok']); self.assertEqual(marks.asked(self.data, marks.KINDLE), self.before)

    def test_a_return_that_failed_leaves_the_collections(self):
        self.write('collections.json', {'ids': {'Ann': 'c1'}})
        amazon = Amazon(B1='L1'); amazon.says = False; self.give(amazon); self.assertEqual(marks.asked(self.data, marks.KINDLE), self.before)

    def test_asks_first_when_the_place_cannot_be_read(self):
        self.at = urllib.error.URLError('down'); amazon = Amazon(B1='L1'); got = self.give(amazon)
        self.assertEqual((got['ok'], got['ask'], amazon.sent), (False, True, []))
        self.assertTrue(self.give(amazon, sure=True)['ok']); self.assertEqual(len(amazon.sent), 1)

    def test_without_an_app_of_their_own_bens_books_have_no_place_to_keep(self):
        self.at = urllib.error.URLError('down'); self.assertTrue(self.give(Amazon(B2='L2'), 'B2')['ok']); self.assertEqual(self.asked, [])

    def test_with_one_the_place_is_kept_from_that_account(self):
        (self.data / 'device-ben.json').write_text('{}'); marks.change(self.data, 'ben', {'S': readers('ben')}); self.at['B2'] = 77
        self.assertTrue(self.give(Amazon(B2='L2'), 'B2')['ok']); self.assertEqual((self.asked, pl.load(self.data, 'ben')['B2'][-1][1]), ([('device-ben.json', 'B2')], 77))
        self.asked.clear(); self.give(Amazon(B1='L1')); self.assertEqual(self.asked, [('device.json', 'B1'), ('device-ben.json', 'B1')])   # both read it

    def test_what_is_not_a_loan_of_this_account_is_left_alone(self):
        for amazon in (Amazon(B2='L2'), Amazon(B1=None)):
            got = self.give(amazon); self.assertFalse(got['ok']); self.assertFalse(got['ask']); self.assertEqual(amazon.sent, [])

    def test_done_only_when_amazons_list_agrees(self):
        amazon = Amazon(B1='L1'); amazon.keeps = 1; self.assertFalse(self.give(amazon)['ok']); self.assertEqual(self.state('B1'), 'Active')
        amazon = Amazon(B1='L1'); amazon.says = False; self.assertFalse(self.give(amazon)['ok'])
        amazon = Amazon(B1='L1'); amazon.lost = True; self.assertTrue(self.give(amazon)['ok']); self.assertEqual(len(amazon.sent), 1)


if __name__ == '__main__':
    unittest.main()
