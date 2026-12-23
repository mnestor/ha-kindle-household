"""Connecting an account with a code, against a stand-in for Amazon."""
import json, os, unittest, urllib.error
from unittest import mock
from files import Case, readers
from shelves import accounts, amazon, connect, db, marks

DONE = {'response': {'success': {'tokens': {'bearer': {'refresh_token': 'R'}, 'mac_dms': {'adp_token': 'A', 'device_private_key': 'K'}}, 'extensions': {'customer_info': {'name': 'Ann Amazon'}}}}}
WAITING = {'response': {'error': {'code': 'Unauthorized'}}}


class Connect(Case):
    def setUp(self):
        super().setUp(); self.t = 1000.; self.titles, self.after, self.pair, self.later, self.asked = 2000, 2, {'public_code': 'ABC123', 'private_code': 'P'}, {}, []
        class S:
            def __init__(s, data): self.assertTrue((data / 'device.json').exists()); self.assertNotEqual(data, self.data)   # tried out apart from the one in use
        def check(s):
            if isinstance(self.titles, Exception): raise self.titles
            return self.titles
        for name, f in (('Session', S), ('check', check)): p = mock.patch.object(amazon, name, f); p.start(); self.addCleanup(p.stop)

    def ask(self, path, body):
        self.asked.append(path)
        if path.endswith('codepair'): return self.pair
        self.after -= 1
        return DONE if self.after < 0 else WAITING

    def sleep(self, seconds):
        self.t += seconds; now = db.read(self.data, 'connect')['state']; self.seen.append(now)
        if now in self.later: self.later.pop(now)()

    def go(self, person='ann'):
        self.seen = []; connect.order(self.data, person, 'start')
        self.job = connect.Job(self.data, json.loads(marks.asked(self.data, marks.CONNECT)), self.ask, self.sleep, lambda: self.t)
        self.job.run(); return db.read(self.data, 'connect')

    def says(self, do, person='ann'): return lambda: connect.order(self.data, person, do, db.read(self.data, 'connect')['id'])
    def file(self, name='device.json'): return self.data / name

    def test_from_the_code_to_the_library(self):
        self.later['found'] = self.says('confirm'); got = self.go()
        self.assertEqual((got['state'], got['account']), ('done', 'Ann Amazon')); self.assertIn('code', self.seen)
        self.assertEqual(json.loads(self.file().read_text())['refresh_token'], 'R'); self.assertEqual(os.stat(self.file()).st_mode & 0o777, 0o600)
        self.assertTrue(marks.asked(self.data, marks.FULL)); self.assertTrue(accounts.load(self.data)['ann']['ok'])
        self.assertNotIn('"R"', json.dumps(db.read(self.data, 'connect')))

    def test_nothing_is_replaced_before_somebody_confirms(self):
        self.file().write_text('{"device_name": "Old one"}'); got = self.go()
        self.assertEqual((got['state'], self.file().read_text()), ('failed', '{"device_name": "Old one"}')); self.assertIn(self.job.device, got['text'])
        self.after = 0; self.later['found'] = self.says('cancel'); self.assertEqual(self.go()['state'], 'cancelled'); self.assertIn('Old one', self.file().read_text())
        self.after = 0; self.later['found'] = self.says('confirm'); self.assertIn('Old one', self.go()['text'])   # to be removed at Amazon

    def test_a_code_nobody_enters_runs_out(self):
        self.after = 10 ** 6; got = self.go(); self.assertEqual(got['state'], 'failed'); self.assertIn('10 minutes', got['text']); self.assertFalse(self.file().exists())

    def test_a_much_smaller_library_is_the_wrong_account(self):
        db.write(self.data, 'library', {'total': 2000}); self.titles = 40; got = self.go()
        self.assertEqual(got['state'], 'failed'); self.assertIn('wrong account', got['text']); self.assertFalse(self.file().exists())

    def test_no_code_or_a_sign_in_amazon_does_not_accept(self):
        self.pair = {}; self.assertIn('no code', self.go()['text']); self.pair = {'public_code': 'A', 'private_code': 'P'}
        self.titles = amazon.NotSignedIn('x'); self.assertIn('does not accept', self.go()['text'])

    def test_the_other_reader_gets_a_file_of_their_own_and_hears_about_places(self):
        self.write('ben.min.json', {'series': [{'k': 'S', 'by': ['ben'], 'books': [{'a': 'B1'}]}], 'standalone': []}); accounts.note(self.data, 'ann', True, name='Ann Amazon')
        found = {}
        def look(): found.update(db.read(self.data, 'connect')); self.says('confirm', 'ben')()
        self.later['found'] = look
        def refuse(k, a): raise urllib.error.HTTPError('u', 403, 'no', {}, None)
        with mock.patch.object(amazon.Kindle, 'place', refuse): got = self.go('ben')
        self.assertEqual((got['state'], found['same']), ('done', 'Ann')); self.assertIn('will have none', found['text'])
        self.assertTrue(self.file('device-ben.json').exists()); self.assertFalse(self.file().exists()); self.assertFalse(marks.asked(self.data, marks.FULL))

    def test_starting_again_ends_the_one_before(self):
        self.later['code'] = lambda: connect.order(self.data, 'ben', 'start'); got = self.go()
        self.assertEqual((got['person'], got['state']), ('ben', 'asking'))   # the second one's, not overwritten by the first


if __name__ == '__main__': unittest.main()
