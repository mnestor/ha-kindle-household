"""The server as Home Assistant's ingress and the integration use it: who may see and change what."""
import http.client, json, threading, time, unittest
from pathlib import Path
from unittest import mock
from files import Case, readers
from shelves import accounts, connect, db, mail_releases, marks, places, upload, web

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
    def shelves(self):
        for n in marks.ids(self.data): db.put(self.data, 'pages', {n: {'owner': n, 'series': [], 'standalone': [], 'title': f'page of {n}', 'recs': []}})


class Api(Web):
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

    def test_somebody_unknown_gets_settings_and_can_say_who_they_are(self):
        self.shelves(); self.assertIn('id="settings-data"', self.call('GET', '/', who=BEN)[1])
        self.assertEqual(self.set(BEN, me='ben')[0], 200); self.assertIn('page of ben', self.call('GET', '/', who=BEN)[1])
        self.assertEqual(self.set({**BEN, 'X-Remote-User-Id': 'u-kim'}, me='ben')[0], 403)   # taken

    def test_nobody_gets_in_past_home_assistant(self):
        self.assertEqual(self.call('GET', '/', who={})[0], 403)
        s = web.servers(self.data, 'k', host='127.0.0.1', port=0, integration_port=0); s[1].server_close(); s = s[0]; threading.Thread(target=s.serve_forever, args=(.02,), daemon=True).start()
        self.addCleanup(s.server_close); self.addCleanup(s.shutdown); self.ports.append(s.server_port)
        self.assertEqual(self.call('GET', '/', port=2)[0], 403); self.assertEqual(self.call('GET', '/health', port=2)[0], 200)

    def test_a_script_tag_in_a_title_stays_text(self):
        self.shelves(); db.put(self.data, 'pages', {'ann': {'owner': 'ann', 'series': [], 'standalone': [], 'title': '</script><b>__TITLE__', 'recs': []}})
        page = self.call('GET', '/?shelf=ann')[1]; self.assertNotIn('</script><b>', page); self.assertIn('__TITLE__"', page)


class Settings(Web):
    MAIL = {'host': 'mail.example.com', 'port': 587, 'security': 'starttls', 'from': 'kindle@example.com', 'to': 'ann@example.com', 'user': 'k', 'password': 'pw-1', 'link': 'http://ha.example.com:8123/x'}

    def test_a_password_never_comes_back(self):
        code, doc = self.set(mail=self.MAIL); self.assertEqual(code, 200); self.assertTrue(doc['mail']['password'] is True)
        self.set(hardcover='tok-1'); self.set(mail={'host': 'other.example.com'})
        self.assertEqual(mail_releases.server(self.data)['password'], 'pw-1')   # left out, it stays
        for path in ('/settings', '/api/settings', '/'): text = json.dumps(self.call('GET', path)[1]); self.assertNotIn('pw-1', text); self.assertNotIn('tok-1', text)

    def test_only_who_manages_home_assistant_changes_what_is_shared(self):
        for change in ({'mail': self.MAIL}, {'hardcover': 'x'}, {'collections': True}, {'join': 'Kim'}, {'leave': 'ben'}, {'test_mail': 'a@example.com'}, {'reader': {'id': 'ann', 'kindle': 'K'}}, {'reader': {'id': 'ann', 'email': 'x@example.com'}}, {'connect': {'person': 'ann', 'do': 'start'}}):
            self.assertEqual(self.set(BEN, **change)[0], 403, change)
        self.assertEqual(self.call('POST', '/api/database', b'x', BEN)[0], 403)
        self.assertNotIn('integration', self.call('GET', '/api/settings', who=BEN)[1]); self.assertEqual(self.call('GET', '/api/settings')[1]['integration']['key'], 'secret')

    def test_nobody_else_sees_an_address(self):
        self.set(mail=self.MAIL); self.set(me='ann'); self.set(reader={'id': 'ann', 'email': 'ann.private@example.com'}); self.set(BEN, me='ben')
        seen = json.dumps(self.call('GET', '/api/settings', who=BEN)[1])
        for private in ('ann.private', 'kindle@example.com', 'mail.example.com', 'u-ann'): self.assertNotIn(private, seen)
        self.assertTrue(json.loads(seen)['mail']['host']); self.assertIn('ann.private', json.dumps(self.call('GET', '/api/settings')[1]))

    def test_everybody_sets_their_own_emails_and_connects_their_own_account(self):
        self.set(BEN, me='ben'); self.assertEqual(self.set(BEN, reader={'id': 'ben', 'alerts': True})[0], 400)   # to where?
        self.assertEqual(self.set(BEN, reader={'id': 'ben', 'alerts': True, 'email': 'ben@example.com'})[0], 200)
        self.assertEqual(marks.state(self.data, 'ben')['settings'], {'alerts': True, 'email': 'ben@example.com'})
        self.assertEqual(self.set(BEN, connect={'person': 'ben', 'do': 'start'})[0], 200); self.assertEqual(json.loads(marks.asked(self.data, marks.CONNECT))['person'], 'ben')

    def test_nonsense_is_refused_with_a_reason(self):
        for change in ({}, {'nope': 1}, {'mail': {'port': 'x'}}, {'mail': {'from': 'x'}}, {'mail': {'host': 'h'}}, {'mail': {'host': 'h\r\nX'}}, {'mail': {'link': 'javascript:x'}}, {'mail': {'extra': 1}}, {'collections': 'yes'}, {'test_mail': 'a@example.com'}, {'reader': 5}, {'reader': {'id': 'ann', 'email': 'x'}}, {'join': 'Kim'}, {'connect': {'person': 'ann', 'do': 'confirm', 'id': 'x'}}):
            code, doc = self.set(**change); self.assertEqual(code, 400, change); self.assertTrue(doc['error'])

    def test_a_reader_with_an_account_is_not_taken_out(self):
        (self.data / 'device-ben.json').write_text('{}'); self.assertEqual(self.set(leave='ben')[0], 400)
        (self.data / 'device-ben.json').unlink(); self.assertEqual(self.set(leave='ben')[0], 200); self.assertEqual(marks.ids(self.data), ['ann'])

    def test_the_collections_follow_the_marks_only_when_wanted(self):
        self.assertFalse(self.call('GET', '/api/settings')[1]['collections'])
        db.write(self.data, 'collections', {'ids': {}, 'refused': [], 'weekly': True}); self.assertTrue(self.call('GET', '/api/settings')[1]['collections'])   # as it was before the switch
        self.set(collections=False); self.assertFalse(self.call('GET', '/api/settings')[1]['collections'])


class First(Web):
    PEOPLE = ()
    def test_a_new_installation_starts_with_adding_readers(self):
        self.assertIn('id="settings-data"', self.call('GET', '/')[1]); self.assertEqual(self.set(join='Ann')[1]['readers'][0]['first'], True)
        self.assertEqual(self.call('GET', '/state', who={'Authorization': 'Bearer secret'}, port=1)[1]['readers'], [])


class Upload(Web):
    def another(self, *names):
        other = self.data / 'other'; (other / 'marks').mkdir(parents=True, exist_ok=True)
        for n in names: marks.join(other, n)
        marks.change(other, names[0].lower(), {'A1': {'note': 'from there'}}); db.write(other, 'mail', {'host': 'there'}); marks.set_person(other, names[0].lower(), user='elsewhere')
        return db.path(other).read_bytes()

    def send(self, body): return self.call('POST', '/api/database', body)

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


class Integration(Web):
    KEY = {'Authorization': 'Bearer secret'}

    def test_only_with_its_key(self):
        for who in ({}, {'Authorization': 'Bearer nope'}, ANN): self.assertEqual(self.call('GET', '/state', who=who, port=1)[0], 401)
        self.assertEqual(self.call('GET', '/api/settings', who=self.KEY, port=1)[0], 404); self.assertEqual(self.call('GET', '/state', who=self.KEY, port=0)[0], 403)

    def test_the_counts_and_the_button(self):
        self.shelves(); accounts.note(self.data, 'ann', False, 'gone')
        code, doc = self.call('GET', '/state', who=self.KEY, port=1); self.assertEqual((code, [r['name'] for r in doc['readers']], doc['sign_in_problem']), (200, ['Ann', 'Ben'], ['Ann: gone']))
        self.assertEqual(self.call('POST', '/new-books', who=self.KEY, port=1)[0], 200); self.assertTrue(marks.asked(self.data, marks.BOOKS))


if __name__ == '__main__': unittest.main()
