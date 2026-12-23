"""What Amazon calls the devices, asked of every connected account."""
import json, unittest, urllib.parse
from unittest import mock
from files import Case
from shelves import amazon, db, devices, marks, settings


class Names(Case):
    def setUp(self):
        super().setUp(); self.answers, self.asked, self.lists = {}, [], {}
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
        def content(session, names):
            if isinstance(own := test.lists.get(session.file, []), Exception): raise own
            return {'own': own}
        for name, what in (('content', content), ('Session', Session), ('CHANGE_PAUSE', 0)): p = mock.patch.object(amazon, name, what); p.start(); self.addCleanup(p.stop)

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


    def both(self): return dict(zip(('device.json', 'device-ben.json'), ({'GetDevices': {'devices': [self.device(id, 'x')]}} for id in ('ID1', 'ID2'))))

    def test_a_device_belongs_to_whose_account_it_is_in(self):
        self.answers = self.both(); marks.give_device(self.data, 'ID2', 'ann')   # somebody chose that one
        self.command('devices'); self.assertEqual(marks.devices(self.data), {'KINDLEOFBEN': 'ben', 'ID1': 'ann', 'ID2': 'ann'})
        marks.give_device(self.data, 'ID1', None)   # nobody's here: a choice too
        self.command('devices'); self.assertNotIn('ID1', marks.devices(self.data))

    def test_one_that_two_accounts_have_is_left_to_the_readers(self):
        self.answers = dict.fromkeys(('device.json', 'device-ben.json'), {'GetDevices': {'devices': [self.device('ID1', 'x')]}})
        self.command('devices'); self.assertNotIn('ID1', marks.devices(self.data))

    def test_what_the_second_reader_bought_is_only_on_their_own_list(self):
        self.answers = self.both(); self.answers['device-ben.json'] = {'GetDevices': {'devices': [self.device('ID3', 'x')]}}
        db.write(self.data, 'devices', {'own': [{'a': 'SHARED', 't': 'x', 'ot': 'Sharing', 'dev': []}]})
        self.lists = {'device-ben.json': [{'a': a, 't': 'x', 'ot': 'Purchase', 'dev': ['ID3']} for a in ('SHARED', 'PRIVATE')]}
        self.command('devices'); self.assertEqual(marks.devices(self.data)['ID3'], 'ben')
        self.assertEqual(marks.readers(self.data), {'SHARED': ['ben']})   # the library does not have the other one
        self.assertEqual([(d['id'], d['books']) for d in settings.devices(self.data)][0], ('ID3', 2))
        for trouble in (RuntimeError('mycd'), OSError('down')):
            self.lists['device-ben.json'] = trouble; self.command('devices')
            self.assertEqual((self.code or 0, settings.devices(self.data)[0]['books']), (0, 2))   # what was known stays

    def test_in_a_shared_account_nobody_knows_whose_it_is(self):
        self.answers = self.both(); db.write(self.data, 'options', {'shared': True})
        self.command('devices'); self.assertEqual(marks.devices(self.data), {'KINDLEOFBEN': 'ben'})


class Books(Case):
    def setUp(self):
        super().setUp(); marks.give_device(self.data, 'KINDLEOFANN', 'ann')
        db.write(self.data, 'series', {'series': [{'k': 'S', 'books': [{'a': 'S1'}, {'a': 'S2'}]}], 'standalone': [{'a': 'B1'}, {'a': 'B2'}]})

    def on(self, **books):
        db.write(self.data, 'devices', {'own': [{'a': a, 't': a, 'ot': 'Purchase', 'dev': [f'KINDLEOF{w.upper()}' for w in who.split()]} for a, who in books.items()]})
        devices.file(self.data); return marks.readers(self.data)

    def say(self, person, item, **fields): marks.change(self.data, person, {item: {k.replace('_', ':'): v for k, v in fields.items()}})

    def test_what_is_on_somebodys_device_is_theirs(self):
        self.assertEqual(self.on(S1='ann', B1='ann ben', B2=''), {'S': ['ann'], 'B1': ['ann', 'ben']})
        self.assertTrue(marks.asked(self.data, marks.REBUILD))

    def test_also_when_somebody_else_has_it(self):
        self.say('ben', 'S', by_ben=True); self.assertEqual(self.on(S1='ann'), {'S': ['ann', 'ben']})

    def test_an_answer_stands(self):
        self.say('ann', 'S', ignored=True); self.say('ann', 'B1', hidden=True); self.say('ann', 'B2', by_ann=True, status='dropped')
        self.assertEqual(self.on(S1='ann', B1='ann', B2='ann'), {'B2': ['ann']}); self.assertEqual(marks.state(self.data, 'ann')['overrides']['B2']['status'], 'dropped')

    def test_each_book_counts_once(self):
        self.on(B1='ann'); self.say('ann', 'B1', by_ann=None)   # Undo leaves no mark behind
        self.assertEqual(self.on(B1='ann'), {}); self.assertEqual(self.on(B1='ann ben'), {'B1': ['ben']})

    def test_nothing_new_asks_for_nothing(self):
        self.on(B1='ann'); before = marks.asked(self.data, marks.REBUILD), marks.asked(self.data, marks.KINDLE)
        self.on(B1='ann'); self.assertEqual((marks.asked(self.data, marks.REBUILD), marks.asked(self.data, marks.KINDLE)), before)

    def test_a_book_the_library_does_not_know_yet_waits(self):
        self.assertEqual(self.on(NEW='ann'), {})
        db.write(self.data, 'series', {'series': [], 'standalone': [{'a': 'NEW'}]}); self.assertEqual(self.on(NEW='ann'), {'NEW': ['ann']})


if __name__ == '__main__': unittest.main()
