"""What Amazon calls the devices, asked of every connected account."""
import json, unittest, urllib.parse
from unittest import mock
from files import Case
from shelves import amazon, db, devices


class Names(Case):
    def setUp(self):
        super().setUp(); self.answers, self.asked = {}, []
        for person in ('device.json', 'device-ben.json'): (self.data / person).write_text('{}')
        db.write(self.data, 'devices', {'own': [{'a': 'A1', 't': 'x', 'dev': ['ID1', 'ID2']}]})
        test = self
        class Session:
            def __init__(self, data, file=None): self.file = file.name
            def get(self, path, headers=None): return path, 'var csrfToken = "tok"'
            def post(self, path, body, headers, tries=3):
                assert path == '/hz/mycd/ajax' and json.loads(dict(urllib.parse.parse_qsl(body))['data']) == {'param': {'GetDevices': {}}}
                test.asked.append(self.file); answer = test.answers[self.file]
                if isinstance(answer, Exception): raise answer
                return json.dumps(answer)
        for name, what in (('Session', Session), ('CHANGE_PAUSE', 0)): p = mock.patch.object(amazon, name, what); p.start(); self.addCleanup(p.stop)

    def names(self): return db.read(self.data, 'amazon_names', {})
    def device(self, id, name): return {'deviceAccountId': id, 'deviceSerialNumber': 'S' + id, 'deviceAccountName': name}

    def test_every_account_names_its_own(self):
        self.answers = {'device.json': {'GetDevices': {'devices': [self.device('ID1', 'Ann&#39;s Kindle'), self.device('ELSE', 'Speaker')]}},
                        'device-ben.json': {'GetDevices': {'success': True, 'devices': [self.device('ID2', 'Phone')]}}}
        self.command('devices'); self.assertEqual(self.names(), {'ID1': "Ann's Kindle", 'ID2': 'Phone'})

    def test_a_refusal_keeps_the_names_and_does_not_stop_the_other_account(self):
        db.write(self.data, 'amazon_names', {'ID1': 'Old'})
        for refusal in ({'GetDevices': {'success': False}}, {'error': 'no'}, OSError('down'), amazon.NotSignedIn('x')):
            self.answers = {'device.json': refusal, 'device-ben.json': {'GetDevices': {'devices': [self.device('ID2', 'Phone')]}}}
            self.command('devices'); self.assertEqual((self.names(), self.code or 0), ({'ID1': 'Old', 'ID2': 'Phone'}, 0))

    def test_an_answer_that_looks_different_tells_its_fields_but_nothing_in_them(self):
        self.answers = dict.fromkeys(('device.json', 'device-ben.json'), {'GetDevices': {'devices': [{'id': 'ID9', 'label': 'Secret name'}]}})
        said = self.command('devices'); self.assertIn('id, label', said); self.assertNotIn('Secret', said); self.assertNotIn('ID9', said)


if __name__ == '__main__': unittest.main()
