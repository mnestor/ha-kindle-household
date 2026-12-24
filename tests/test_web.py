"""The server as Home Assistant's ingress and the integration use it: who may see and change what."""
import base64, hashlib, http.client, json, re, sqlite3, tempfile, threading, time, unittest
from pathlib import Path
from unittest import mock
from files import Case, readers
from shelves import accounts, connect, db, mail_releases, marks, places, progress, upload, web

ANN = {'X-Remote-User-Id': 'u-ann', 'X-Remote-User-Display-Name': 'Ann A.', 'X-Remote-User-Groups': 'system-admin'}
BEN = {'X-Remote-User-Id': 'u-ben', 'X-Remote-User-Name': 'ben', 'X-Remote-User-Groups': 'system-users'}


class Web(Case):
    def setUp(self):
        super().setUp()
        for h in (web.Pages, web.Integration): p = mock.patch.object(h, 'log_message', lambda *a: None); p.start(); self.addCleanup(p.stop)
        self.ports = []
        for s in web.servers(self.data, 'secret', host='127.0.0.1', port=0, integration_port=0, ingress='127.0.0.1'):
            threading.Thread(target=s.serve_forever, args=(.02,), daemon=True).start(); self.addCleanup(s.server_close); self.addCleanup(s.shutdown); self.ports.append(s.server_port)
        self.server = s

    def call(self, method, path, body=None, who=ANN, port=0):
        c = http.client.HTTPConnection('127.0.0.1', self.ports[port], timeout=5)
        c.request(method, path, body if isinstance(body, bytes) or body is None else json.dumps(body), who); r = c.getresponse(); text = r.read(); c.close()
        return r.status, json.loads(text) if 'json' in r.headers['Content-Type'] else text.decode()

    def set(self, who=ANN, **change): return self.call('PATCH', '/api/settings', change, who)
    def integration(self, path, body): return self.call('POST', path, body, {'Authorization': 'Bearer secret'}, 1)
    def shelves(self):
        for n in marks.ids(self.data): db.put(self.data, 'pages', {n: {'owner': n, 'series': [], 'standalone': [], 'title': f'page of {n}', 'recs': []}})


class Api(Web):
    def setUp(self): super().setUp(); marks.set_person(self.data, 'ann', user='u-ann'); marks.set_person(self.data, 'ben', user='u-ben')

    def test_everybody_changes_their_own_shelf_only(self):
        self.assertEqual(self.call('PATCH', '/api/state/ben', {'changes': {'A1': {'status': 'dropped'}}})[0], 403)   # not even who manages Home Assistant
        self.assertEqual(self.call('PATCH', '/api/state/ann', {'changes': {'A1': {'by:ben': True}}})[0], 400)
        self.assertEqual(self.call('PATCH', '/api/state/ann', {'changes': {'A1': {'by:ben': None}}})[0], 400)
        self.assertEqual(marks.readers(self.data), {})
        for who, id in ((ANN, 'ann'), (BEN, 'ben')): self.assertEqual(self.call('PATCH', f'/api/state/{id}', {'changes': {'A1': {f'by:{id}': True}}}, who)[0], 200)
        self.assertEqual((marks.readers(self.data), self.call('GET', '/api/state/ben')[0]), ({'A1': ['ann', 'ben']}, 200))

    def test_patch_then_get(self):
        code, doc = self.call('PATCH', '/api/state/ann', {'changes': {'A1': {'status': 'dropped'}}})
        self.assertEqual((code, doc['overrides']), (200, {'A1': {'status': 'dropped'}}))
        self.assertEqual(self.call('GET', '/api/state/ann')[1]['overrides'], doc['overrides']); self.assertEqual(self.call('GET', '/api/state/ben')[1]['overrides'], {})

    def test_one_return_at_a_time(self):
        code, doc = self.call('PATCH', '/api/kindle', {'return': 'B0H2D1KJRX'}); self.assertEqual((code, doc['returning']), (200, True))
        self.assertEqual(self.call('PATCH', '/api/kindle', {'return': 'B0HC3MN1X8'})[0], 409)
        for bad in ({'return': '../x'}, {'return': 5}, {'return': 'B0H2D1KJRX', 'sure': 'yes'}): self.assertEqual(self.call('PATCH', '/api/kindle', bad)[0], 400, bad)

    def test_asking_for_new_books(self):
        self.assertEqual(self.call('GET', '/api/kindle')[1]['state'], 'idle')
        code, doc = self.call('PATCH', '/api/kindle', {'want': 'books'}); self.assertEqual((code, doc['state'], doc['what']), (200, 'waiting', 'books'))
        first = marks.asked(self.data, marks.BOOKS)
        self.call('PATCH', '/api/kindle', {'want': 'books'}); self.assertEqual(marks.asked(self.data, marks.BOOKS), first)   # a second tap changes nothing
        db.write(self.data, 'now', {'state': 'done', 'what': 'books', 'at': time.time(), 'books_at': time.time(), 'done': {'books': first, 'marks': ''}})
        self.assertEqual(self.call('PATCH', '/api/kindle', {'want': 'books'})[0], 429)
        for bad in ({'want': 'all'}, b'{'): self.assertEqual(self.call('PATCH', '/api/kindle', bad)[0], 400)

    def test_bad_requests(self):
        for bad in (b'{', {'changes': []}, {'changes': {'A': {'status': 'dumb'}}}, {'settings': {'alerts': True}}): self.assertEqual(self.call('PATCH', '/api/state/ann', bad)[0], 400, bad)
        for path in ('/api/state/nobody', '/api/state', '/api/state/ann/x', '/nope', '/api'): self.assertEqual(self.call('GET', path)[0], 404, path)
        self.assertEqual(self.call('GET', '/health', who={}), (200, {'ok': True}))


class Login(Web):
    def test_everybody_gets_their_own_shelf_and_can_open_the_other(self):
        self.shelves(); marks.set_person(self.data, 'ann', user='u-ann'); marks.set_person(self.data, 'ben', user='u-ben')
        for who, own, other in ((ANN, 'ann', 'ben'), (BEN, 'ben', 'ann')):
            page = self.call('GET', '/', who=who)[1]; self.assertIn(f'"title":"page of {own}"', page); self.assertIn(f'"viewer":"{own}"', page)
            page = self.call('GET', f'/?shelf={other}', who=who)[1]; self.assertIn(f'"title":"page of {other}"', page); self.assertIn(f'"viewer":"{own}"', page)
        self.assertEqual(self.call('GET', '/?shelf=kim')[0], 404)

    def test_somebody_unknown_gets_settings_until_an_administrator_links_them(self):
        self.shelves(); self.assertIn('id="settings-data"', self.call('GET', '/', who=BEN)[1])
        self.assertEqual(self.set(BEN, reader={'id': 'ben', 'user': 'u-ben'})[0], 403)
        self.assertEqual(self.set(reader={'id': 'ben', 'user': 'u-ben'})[0], 200); self.assertIn('page of ben', self.call('GET', '/', who=BEN)[1])

    def test_nobody_gets_in_past_home_assistant(self):
        self.assertEqual(self.call('GET', '/', who={})[0], 403)
        s = web.servers(self.data, 'k', host='127.0.0.1', port=0, integration_port=0); s[1].server_close(); s = s[0]; threading.Thread(target=s.serve_forever, args=(.02,), daemon=True).start()
        self.addCleanup(s.server_close); self.addCleanup(s.shutdown); self.ports.append(s.server_port)
        self.assertEqual(self.call('GET', '/', port=2)[0], 403); self.assertEqual(self.call('GET', '/health', port=2)[0], 200)

    def test_a_script_tag_in_a_title_stays_text(self):
        self.shelves(); db.put(self.data, 'pages', {'ann': {'owner': 'ann', 'series': [], 'standalone': [], 'title': '</script><b>__TITLE__', 'recs': []}})
        page = self.call('GET', '/?shelf=ann')[1]; self.assertNotIn('</script><b>', page); self.assertIn('__TITLE__"', page)


class Settings(Web):
    MAIL = {'host': 'mail.example.com', 'port': 587, 'security': 'starttls', 'from': 'kindle@example.com', 'to': 'ann@example.com', 'user': 'k', 'password': 'pw-1'}

    def test_a_password_never_comes_back(self):
        db.write(self.data, 'mail', self.MAIL); self.assertEqual(self.call('GET', '/api/settings')[1]['mail'], {'host': 'mail.example.com', 'from': 'kindle@example.com', 'to': 'ann@example.com'})
        for path in ('/settings', '/api/settings', '/'): text = json.dumps(self.call('GET', path)[1]); self.assertNotIn('pw-1', text)

    def test_the_mails_link_to_where_the_app_was_opened(self):
        db.write(self.data, 'mail', self.MAIL); code, doc = self.set(link='http://ha.example.com:8123/x'); self.assertEqual((code, doc['link']), (200, 'http://ha.example.com:8123/x'))
        self.assertEqual(mail_releases.server(self.data)['link'], 'http://ha.example.com:8123/x')

    def test_only_who_manages_home_assistant_changes_what_is_shared(self):
        for change in ({'link': 'http://x.example.com'}, {'collections': True}, {'join': {'name': 'Kim'}}, {'begin': 'Kim'}, {'shared': True}, {'leave': 'ben'}, {'restore': 'x'}, {'test_mail': 'a@example.com'}, {'device': {'id': 'K1', 'person': 'ann'}}, {'reader': {'id': 'ann', 'email': 'x@example.com'}}, {'connect': {'person': 'ann', 'do': 'start'}}):
            self.assertEqual(self.set(BEN, **change)[0], 403, change)
        self.assertEqual(self.call('POST', '/api/database', b'x', BEN)[0], 403)
        self.assertNotIn('integration', self.call('GET', '/api/settings', who=BEN)[1]); self.assertEqual(self.call('GET', '/api/settings')[1]['integration']['key'], 'secret')

    def test_the_code_of_an_account_is_for_who_connects_it(self):
        self.set(reader={'id': 'ann', 'user': 'u-ann'}); self.set(reader={'id': 'ben', 'user': 'u-ben'}); full = {'id': 'x', 'state': 'code', 'code': 'AB12', 'until': 1, 'account': 'Ann Amazon'}
        connecting = lambda who: self.call('GET', '/api/settings', who=who)[1]['connect']
        db.write(self.data, 'connect', {**full, 'person': 'ann'}); self.assertEqual(connecting(BEN), {'person': 'ann', 'state': 'code'}); self.assertEqual(connecting(ANN)['code'], 'AB12')
        db.write(self.data, 'connect', {**full, 'person': 'ben'}); self.assertEqual((connecting(BEN)['code'], connecting(ANN)['code']), ('AB12', 'AB12'))

    def test_a_password_is_not_sent_without_encryption(self):
        with mock.patch.object(mail_releases.smtplib, 'SMTP') as smtp:
            db.write(self.data, 'mail', {**self.MAIL, 'security': 'none'}); code, doc = self.set(test_mail='a@example.com')
            self.assertEqual(code, 400); self.assertIn('encryption', doc['error']); smtp.assert_not_called()
            db.write(self.data, 'mail', {**self.MAIL, 'security': 'none', 'user': '', 'password': ''}); self.assertEqual(self.set(test_mail='a@example.com')[0], 200)   # a relay at home that asks for nothing

    def test_a_title_with_a_line_break_does_not_stop_a_mail(self):
        with mock.patch.object(mail_releases.smtplib, 'SMTP') as smtp:
            mail_releases.send(self.MAIL, 'Out today: A\r\nBcc: x@example.com', 'text')
            msg = smtp.return_value.__enter__.return_value.send_message.call_args[0][0]
        self.assertEqual((msg['Subject'], msg['Bcc']), ('Out today: A Bcc: x@example.com', None))

    def test_nobody_else_sees_an_address(self):
        db.write(self.data, 'mail', self.MAIL); self.set(reader={'id': 'ann', 'user': 'u-ann', 'email': 'ann.private@example.com'}); self.set(reader={'id': 'ben', 'user': 'u-ben'})
        seen = json.dumps(self.call('GET', '/api/settings', who=BEN)[1])
        for private in ('ann.private', 'kindle@example.com', 'mail.example.com', 'u-ann'): self.assertNotIn(private, seen)
        self.assertTrue(json.loads(seen)['mail']['host']); self.assertIn('ann.private', json.dumps(self.call('GET', '/api/settings')[1]))

    def test_everybody_sets_their_own_emails_and_connects_their_own_account(self):
        self.set(reader={'id': 'ben', 'user': 'u-ben'}); self.assertEqual(self.set(BEN, reader={'id': 'ben', 'alerts': True})[0], 400)   # to where?
        self.assertEqual(self.set(BEN, reader={'id': 'ben', 'alerts': True, 'email': 'ben@example.com'})[0], 200)
        self.assertEqual(marks.state(self.data, 'ben')['settings'], {'alerts': True, 'email': 'ben@example.com'})
        self.assertEqual(self.set(BEN, connect={'person': 'ben', 'do': 'start'})[0], 200); self.assertEqual(json.loads(marks.asked(self.data, marks.CONNECT))['person'], 'ben')

    def test_nonsense_is_refused_with_a_reason(self):
        for change in ({}, {'nope': 1}, {'hardcover': 'x'}, {'mail': self.MAIL}, {'link': 'javascript:x'}, {'link': 5}, {'collections': 'yes'}, {'test_mail': 'a@example.com'}, {'reader': 5}, {'reader': {'id': 'ann', 'email': 'x'}}, {'join': {'name': 'Kim'}}, {'join': 'Kim'}, {'begin': 'Kim'}, {'shared': 'yes'}, {'me': 'ann'}, {'connect': {'person': 'ann', 'do': 'confirm', 'id': 'x'}}):
            code, doc = self.set(**change); self.assertEqual(code, 400, change); self.assertTrue(doc['error'])

    def test_a_reader_with_an_account_is_not_taken_out(self):
        (self.data / 'device-ben.json').write_text('{}'); self.assertEqual(self.set(leave='ben')[0], 400)
        (self.data / 'device-ben.json').unlink(); self.assertEqual(self.set(leave='ben')[0], 200); self.assertEqual(marks.ids(self.data), ['ann'])

    def test_every_device_gets_an_owner_and_a_name(self):
        item = lambda a, *d: {'a': a, 't': f'Title &amp; {a}', 'dev': list(d)}
        db.write(self.data, 'devices', {'own': [item('A1', 'K1', 'PHONE'), item('A2', 'K1'), item('A3', 'K1')], 'devmap': {}})
        first = lambda doc: doc['devices'][0]
        self.assertEqual(first(self.call('GET', '/api/settings')[1]), {'id': 'K1', 'name': '', 'called': '', 'person': None, 'books': 3, 'titles': ['Title & A1', 'Title & A2']})
        db.write(self.data, 'amazon_names', {'K1': 'Kitchen Kindle'}); self.assertEqual(first(self.call('GET', '/api/settings')[1])['called'], 'Kitchen Kindle')
        self.set(device={'id': 'PHONE', 'person': 'ben'}); self.set(device={'id': 'K1', 'person': 'ben'}); code, doc = self.set(device={'id': 'K1', 'name': ' Old Kindle '})
        self.assertEqual((code, first(doc)['name'], first(doc)['person']), (200, 'Old Kindle', 'ben')); self.assertEqual(marks.devices(self.data)['PHONE'], 'ben'); self.assertTrue(marks.asked(self.data, marks.REBUILD))
        self.assertIsNone(first(self.set(device={'id': 'K1', 'person': None})[1])['person'])
        self.assertEqual([d['id'] for d in doc['devices']], ['K1', 'PHONE', 'KINDLEOFBEN'])   # one that has an owner and no books any more is still there
        for bad in ({'id': 'NOPE', 'person': 'ann'}, {'id': 'K1'}, {'id': 'K1', 'person': 'kim'}, {'id': 'K1', 'x': 1}, 5): self.assertEqual(self.set(device=bad)[0], 400, bad)
        self.assertNotIn('K1', json.dumps(self.call('GET', '/api/settings', who=BEN)[1]))

    def test_how_far_a_sync_is_reaches_the_pages_and_settings(self):
        accounts.note(self.data, 'ann', True)
        for path in ('/api/kindle', '/api/settings'): self.assertEqual(self.call('GET', path)[1]['sync']['state'], 'running', path)
        progress.start(self.data); progress.failed(self.data, 'broken'); self.assertEqual(self.call('PATCH', '/api/kindle', {'want': 'library'})[1]['sync']['state'], 'running'); self.assertTrue(marks.asked(self.data, marks.FULL))
        self.assertTrue(self.call('GET', '/api/settings')[1]['shelves'])

    def test_sharing_one_account_makes_the_pages_again(self):
        self.assertFalse(self.call('GET', '/api/settings')[1]['shared']); code, doc = self.set(shared=True); self.assertEqual((code, doc['shared']), (200, True)); self.assertTrue(marks.asked(self.data, marks.REBUILD))
        self.assertEqual(self.set(connect={'person': 'ben', 'do': 'start'})[0], 400)

    def test_the_collections_follow_the_marks_only_when_wanted(self):
        self.assertFalse(self.call('GET', '/api/settings')[1]['collections'])
        db.write(self.data, 'collections', {'ids': {}, 'refused': [], 'weekly': True}); self.assertTrue(self.call('GET', '/api/settings')[1]['collections'])   # as it was before the switch
        self.set(collections=False); self.assertFalse(self.call('GET', '/api/settings')[1]['collections'])


class First(Web):
    PEOPLE = ()
    def test_the_administrator_becomes_the_first_reader_by_connecting(self):
        code, doc = self.set(begin='Ann'); r = doc['readers'][0]; self.assertEqual((code, r['name'], r['user'], r['you'], r['first'], doc['connect']['state']), (200, 'Ann', 'u-ann', True, True, 'asking'))
        self.assertEqual(json.loads(marks.asked(self.data, marks.CONNECT))['do'], 'start')
        self.integration('/users', {'users': [{'id': 'u-ann', 'name': 'Ann A.'}, {'id': 'u-ben', 'name': 'Ben B.'}]})
        doc = self.set(join={'name': 'Ben', 'user': 'u-ben'})[1]; self.assertEqual([(r['name'], r['user']) for r in doc['readers']], [('Ann', 'u-ann'), ('Ben', 'u-ben')])

    def test_a_login_nobody_knows_adds_no_reader(self):
        self.set(begin='Ann'); self.assertEqual(self.set(join={'name': 'Ben', 'user': 'u-x'})[0], 400); self.assertEqual(marks.ids(self.data), ['ann'])
        self.assertEqual(self.set(join={'name': 'Ben'})[0], 200)   # somebody without a login

    def test_a_new_installation_has_no_readers(self):
        self.assertIn('id="settings-data"', self.call('GET', '/')[1])
        self.assertEqual(self.call('GET', '/state', who={'Authorization': 'Bearer secret'}, port=1)[1]['readers'], [])


class Upload(Web):
    def another(self, *names):
        other = self.data / 'other'; (other / 'marks').mkdir(parents=True, exist_ok=True)
        for n in names: marks.join(other, n)
        marks.change(other, names[0].lower(), {'A1': {'note': 'from there'}}); db.write(other, 'mail', {'host': 'there'}); marks.set_person(other, names[0].lower(), user='elsewhere')
        return db.path(other).read_bytes()

    def send(self, body): return self.call('POST', '/api/database', body)

    def in_pieces(self, *pieces):
        """As Home Assistant passes an upload on: without saying how long it is."""
        c = http.client.HTTPConnection('127.0.0.1', self.ports[0], timeout=5)
        try: c.request('POST', '/api/database', iter(pieces), {**ANN, 'Content-Type': 'application/octet-stream'}, encode_chunked=True)
        except (BrokenPipeError, ConnectionResetError): pass   # refused before all of it was sent
        r = c.getresponse(); out = r.status, json.loads(r.read()); c.close()
        return out

    def test_an_upload_as_home_assistant_passes_it_on(self):
        with tempfile.TemporaryDirectory() as folder:
            other = Path(folder); (other / 'marks').mkdir(); marks.join(other, 'Ann'); body = db.path(other).read_bytes()
        code, got = self.in_pieces(*(body[i:i + 5000] for i in range(0, len(body), 5000))); self.assertEqual((code, got.get('readers')), (200, ['Ann']))
        self.assertEqual(db.path(self.data).with_name('upload.db').read_bytes(), body)

    def test_one_in_pieces_has_the_same_limit(self):
        with mock.patch.object(web, 'MAX_DATABASE', 600 * 1024):
            code, got = self.in_pieces(*[b'x' * 100_000] * 7); self.assertEqual(code, 413); self.assertIn('too big', got['error'])
        self.assertEqual(self.in_pieces()[0], 413); self.assertFalse(db.path(self.data).with_name('upload.db').exists())

    def test_a_request_without_an_end_is_cut_off(self):
        sent = []
        def forever():
            for _ in range(200): sent.append(1); yield b'x' * 50_000
        with mock.patch.object(web, 'MAX_DATABASE', 600_000):
            c = http.client.HTTPConnection('127.0.0.1', self.ports[0], timeout=5)
            with self.assertRaises(OSError): c.request('PATCH', '/api/kindle', forever(), ANN, encode_chunked=True); c.getresponse().read(); raise AssertionError('all of it was read')
            c.close()
        self.assertLess(len(sent), 200)

    def test_somebody_who_stops_sending_is_not_waited_for(self):
        with mock.patch.object(web.Pages, 'timeout', 0.2):
            c = http.client.HTTPConnection('127.0.0.1', self.ports[0], timeout=3)
            c.putrequest('PATCH', '/api/kindle'); [c.putheader(*h) for h in {**ANN, 'Content-Length': '50'}.items()]; c.endheaders(b'{"want"')
            self.assertEqual(c.getresponse().status, 408); c.close()

    def test_it_takes_the_place_of_the_old_one_which_is_kept(self):
        marks.change(self.data, 'ann', {'A1': {'note': 'from here'}}); db.write(self.data, 'mail', {'host': 'here'}); marks.set_person(self.data, 'ann', user='u-ann'); (self.data / 'device.json').write_text('{}')
        code, doc = self.send(self.another('Ann', 'Ben')); self.assertEqual((code, doc), (200, {'readers': ['Ann', 'Ben'], 'marks': 1}))
        self.assertEqual(marks.state(self.data, 'ann')['overrides']['A1']['note'], 'from here')   # not while something may be running
        self.command('swap'); self.assertEqual(marks.state(self.data, 'ann')['overrides']['A1']['note'], 'from there')
        self.assertEqual((db.read(self.data, 'mail'), marks.people(self.data)[0]['user']), ({'host': 'here'}, 'u-ann')); self.assertTrue((self.data / 'device.json').exists())
        self.assertEqual(len(list((self.data / 'marks').glob('shelves-before-*.db'))), 1); self.assertFalse(db.path(self.data).with_name(upload.NEW).exists())

    def test_with_other_readers_the_sign_ins_are_not_mixed_up(self):
        (self.data / 'device.json').write_text('{}'); accounts.note(self.data, 'ann', True, name='A')
        self.send(self.another('Kim')); self.command('swap')
        self.assertFalse((self.data / 'device.json').exists()); self.assertEqual((marks.ids(self.data), accounts.load(self.data)), (['kim'], {}))

    def test_anything_else_is_refused_and_changes_nothing(self):
        good = self.another('Ann')
        for bad in (b'hello', good[:5000], b'SQLite format 3\0' + b'x' * 9000):
            code, doc = self.send(bad); self.assertEqual(code, 400); self.assertTrue(doc['error'])
        self.command('swap'); self.assertEqual(marks.ids(self.data), ['ann', 'ben'])

    def test_one_that_would_break_the_shelves_is_refused(self):
        self.another('Ann'); file = db.path(self.data / 'other'); good = file.read_bytes()
        for spoil in ('ALTER TABLE people DROP COLUMN user', 'DROP TABLE devices', "UPDATE marks SET value='{'", "INSERT INTO entries VALUES ('pages', 'ann', 'x', '')",
                      "INSERT INTO readers VALUES ('A1', 'nobody', '')", 'CREATE TRIGGER t AFTER INSERT ON marks BEGIN DELETE FROM marks; END'):
            file.write_bytes(good); c = sqlite3.connect(file); c.execute(spoil); c.commit(); c.close()
            code, doc = self.send(file.read_bytes()); self.assertEqual(code, 400, spoil); self.assertTrue(doc['error'])
        self.assertEqual([f.name for f in (self.data / 'marks').iterdir()], [db.NAME])   # nothing of the trying is left

    def test_what_was_replaced_can_be_put_back(self):
        marks.change(self.data, 'ann', {'A1': {'note': 'from here'}}); self.send(self.another('Ann', 'Ben')); self.command('swap')
        [copy] = self.call('GET', '/api/settings')[1]['copies']; self.assertRegex(copy['at'], r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$')
        code, doc = self.set(restore=copy['name']); self.assertEqual((code, doc['importing']), (200, True)); self.command('swap')
        self.assertEqual(marks.state(self.data, 'ann')['overrides']['A1']['note'], 'from here'); self.assertEqual(len(self.call('GET', '/api/settings')[1]['copies']), 2)   # going back again works too

    def test_only_a_kept_copy_can_be_put_back_and_only_by_who_manages(self):
        for name in ('shelves.db', '../device.json', 'shelves-before-20260101-000000.db', 5): self.assertEqual(self.set(restore=name)[0], 400, name)
        self.assertEqual(self.set(BEN, restore='x')[0], 403); self.assertNotIn('copies', self.call('GET', '/api/settings', who=BEN)[1])

    def test_one_that_went_bad_while_it_waited_is_not_tried_for_ever(self):
        self.send(self.another('Ann')); file = db.path(self.data).with_name(upload.NEW); file.write_text('x')
        with self.assertRaises(ValueError): upload.swap(self.data)
        self.assertFalse(file.exists()); self.assertEqual(marks.ids(self.data), ['ann', 'ben'])


class Browser(Web):
    def test_only_the_scripts_of_the_app_run(self):
        self.shelves()
        for path in ('/?shelf=ann', '/settings'):
            c = http.client.HTTPConnection('127.0.0.1', self.ports[0], timeout=5); c.request('GET', path, None, ANN); r = c.getresponse(); page = r.read().decode(); c.close()
            policy = dict(p.strip().split(' ', 1) for p in r.headers['Content-Security-Policy'].split(';'))
            [script] = re.findall('<script>(.*?)</script>', page, re.S)
            self.assertIn(f"'sha256-{base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()}'", policy['script-src']); self.assertNotIn('unsafe', policy['script-src'])
            self.assertEqual((policy['frame-ancestors'], policy['connect-src'], policy['base-uri']), ("'self'", "'self'", "'none'"))


class Integration(Web):
    KEY = {'Authorization': 'Bearer secret'}

    def test_only_with_its_key(self):
        for who in ({}, {'Authorization': 'Bearer nope'}, ANN): self.assertEqual(self.call('GET', '/state', who=who, port=1)[0], 401)
        self.assertEqual(self.call('GET', '/api/settings', who=self.KEY, port=1)[0], 404); self.assertEqual(self.call('GET', '/state', who=self.KEY, port=0)[0], 403)

    def test_it_tells_who_can_log_in(self):
        offered = lambda: {u['id']: u['name'] for u in self.call('GET', '/api/settings')[1]['users']}
        self.call('GET', '/', who=BEN); self.assertEqual(offered(), {'u-ann': 'Ann A.', 'u-ben': 'ben'}); self.assertFalse(self.call('GET', '/api/settings')[1]['all_users'])   # who opened it
        self.assertEqual(self.integration('/users', {'users': [{'id': 'u-ann', 'name': 'Ann A.'}, {'id': 'u-kim', 'name': 'Kim'}]})[0], 200)
        self.assertEqual(offered(), {'u-ann': 'Ann A.', 'u-kim': 'Kim'}); self.assertTrue(self.call('GET', '/api/settings')[1]['all_users'])
        for bad in ({}, {'users': 5}, {'users': [{'id': 'x'}]}, {'users': [{'id': 5, 'name': 'x'}]}): self.assertEqual(self.integration('/users', bad)[0], 400, bad)
        self.assertEqual(self.call('POST', '/users', {'users': []}, port=1)[0], 401)

    def test_the_counts_and_the_button(self):
        self.shelves(); accounts.note(self.data, 'ann', False, 'gone')
        code, doc = self.call('GET', '/state', who=self.KEY, port=1); self.assertEqual((code, [r['name'] for r in doc['readers']], doc['sign_in_problem']), (200, ['Ann', 'Ben'], ['Ann: gone']))
        self.assertEqual(self.call('POST', '/new-books', who=self.KEY, port=1)[0], 200); self.assertTrue(marks.asked(self.data, marks.BOOKS))


if __name__ == '__main__': unittest.main()
