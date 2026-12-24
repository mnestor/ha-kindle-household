"""Without Home Assistant: a proxy in front signs people in, and the settings come from the environment."""
import json, os, socket, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
from files import APP, ROOT, Case
from shelves import app, config, db, hardcover, mail_releases, marks, settings, standalone, upload
from test_web import Web

ENV = {'TRUSTED_PROXY': '127.0.0.1', 'PUBLIC_URL': 'https://books.example.com', 'ADMIN_GROUPS': 'admins'}
ANN = {'Remote-User': 'ann', 'Remote-Name': 'Ann A.', 'Remote-Groups': 'users,admins'}
BEN = {'Remote-User': 'ben', 'Remote-Groups': 'users'}


def environment(test, **more):
    p = mock.patch.dict(os.environ, {**ENV, **more}); p.start(); test.addCleanup(p.stop)


class Start(unittest.TestCase):
    def wrong(self, **env): return standalone.wrong({k: v for k, v in {**ENV, **env}.items() if v is not None})

    def test_it_is_off_unless_a_proxy_is_named(self):
        self.assertFalse(standalone.on({})); self.assertTrue(standalone.on(ENV)); self.assertEqual(self.wrong(), [])

    def test_it_does_not_start_when_anybody_could_get_in_or_nobody_could_manage_it(self):
        for name, value in (('TRUSTED_PROXY', '0.0.0.0/0'), ('TRUSTED_PROXY', '::/0'), ('TRUSTED_PROXY', '192.0.2.300'), ('TRUSTED_PROXY', '*'), ('TRUSTED_PROXY', ' , '),
                            ('PUBLIC_URL', None), ('PUBLIC_URL', 'books.example.com'), ('ADMIN_GROUPS', None), ('ADMIN_GROUPS', ' ,'), ('USER_HEADER', 'Remote User')):
            self.assertIn(name, ' '.join(self.wrong(**{name: value})), (name, value))
        self.assertEqual(self.wrong(ADMIN_GROUPS=None, ADMIN_USERS='ann'), []); self.assertEqual(self.wrong(TRUSTED_PROXY='traefik, 192.0.2.0/24'), [])

    def test_a_setting_that_is_wrong_is_named_without_its_value_when_it_is_secret(self):
        for name, value in (('SYNC_DAY', 'someday'), ('SYNC_TIME', '25:00'), ('MAIL_PORT', 'x'), ('MAIL_PORT', '0'), ('MAIL_SECURITY', 'ssl'), ('MAIL_FROM', 'nobody'), ('MAIL_PASSWORD_FILE', '/nowhere/at-all')):
            self.assertIn(name, ' '.join(self.wrong(**{name: value})), name)
        self.assertNotIn('pw-1', ' '.join(self.wrong(MAIL_PASSWORD='pw-1', MAIL_PASSWORD_FILE='/x')))

    def test_the_app_ends_and_says_why(self):
        with tempfile.TemporaryDirectory() as d:
            env = {**{k: v for k, v in os.environ.items() if k not in ENV}, 'TRUSTED_PROXY': '192.0.2.1'}
            r = subprocess.run([sys.executable, '-m', 'shelves', '--data', d, 'app'], env=env, cwd=APP, capture_output=True, text=True, timeout=20)
            self.assertNotEqual(r.returncode, 0); self.assertIn('PUBLIC_URL', r.stderr); self.assertNotIn('Traceback', r.stderr); self.assertEqual(list(Path(d).iterdir()), [])


class Proxies(unittest.TestCase):
    def test_a_name_is_looked_up_and_one_that_is_unknown_lets_nobody_in(self):
        asked = []
        def look(host, *_a, **_k):
            asked.append(host)
            if host == 'gone': raise socket.gaierror
            return [(socket.AF_INET, None, None, '', ('192.0.2.7', 0))]
        with mock.patch('socket.getaddrinfo', look):
            p = standalone.Proxy({**ENV, 'TRUSTED_PROXY': 'traefik, 198.51.100.0/24'})
            self.assertEqual([p.trusts(a) for a in ('192.0.2.7', '192.0.2.8', '198.51.100.9', '127.0.0.1')], [True, False, True, False])
            self.assertEqual(asked, ['traefik'])   # remembered for a moment, or every request would ask
            self.assertFalse(standalone.Proxy({**ENV, 'TRUSTED_PROXY': 'gone'}).trusts('192.0.2.7'))


class Configured(Case):
    def test_the_settings_come_from_the_environment(self):
        environment(self, SYNC_DAY='Friday', SYNC_TIME='21:30', MAIL_SERVER='mail.example.com', MAIL_PORT='587', MAIL_FROM='k@example.com', MAIL_USER='k', MAIL_PASSWORD='pw-1', HARDCOVER_TOKEN='tok-1')
        self.assertEqual(config.times(self.data)['weekly'], [4, 21, 30]); self.assertEqual(config.times(self.data)['keepalive'], [None, 6, 0])
        self.assertEqual({k: config.mail(self.data)[k] for k in ('host', 'port', 'security', 'password')}, {'host': 'mail.example.com', 'port': 587, 'security': 'starttls', 'password': 'pw-1'})
        self.assertTrue(hardcover.sign_in(self.data))

    def test_a_secret_can_be_in_a_file(self):
        file = self.data / 'secret'; file.write_text('pw-2\n')
        environment(self, MAIL_SERVER='mail.example.com', MAIL_PASSWORD_FILE=str(file), HARDCOVER_TOKEN_FILE=str(file))
        self.assertEqual(config.mail(self.data)['password'], 'pw-2'); self.assertTrue(hardcover.sign_in(self.data))

    def test_the_emails_link_to_the_public_address(self):
        environment(self, MAIL_SERVER='mail.example.com', MAIL_FROM='k@example.com'); app.App(self.data, None)
        self.assertEqual(mail_releases.server(self.data)['link'], 'https://books.example.com')

    def test_the_web_process_is_not_given_the_secrets(self):
        env = app.web_environment({**ENV, 'SUPERVISOR_TOKEN': 'a', 'HARDCOVER_TOKEN': 'b', 'MAIL_PASSWORD': 'c', 'MAIL_PASSWORD_FILE': '/x'}, 'key')
        self.assertEqual(env, {**ENV, 'SHELVES_KEY': 'key'})

    def test_the_emails_do_not_send_anybody_to_home_assistant(self):
        self.assertIn('in Home Assistant', mail_releases.lost()); environment(self); self.assertNotIn('Home Assistant', mail_releases.lost()); self.assertIn('Settings', mail_releases.lost())


class Login(Web):
    def setUp(self): environment(self); super().setUp(); self.shelves(); marks.set_person(self.data, 'ann', user='ann'); marks.set_person(self.data, 'ben', user='ben')

    def test_the_proxy_says_whose_shelf_opens(self):
        for who, own in ((ANN, 'ann'), (BEN, 'ben')): self.assertIn(f'"title":"page of {own}"', self.call('GET', '/', who=who)[1])
        self.assertEqual(self.call('GET', '/api/settings', who=ANN)[1]['you'], {'id': 'ann', 'name': 'Ann A.', 'admin': True}); self.assertEqual(self.call('GET', '/api/settings', who=BEN)[1]['you'], {'id': 'ben', 'name': 'ben', 'admin': False})
        self.assertEqual(self.set(BEN, collections=True)[0], 403)

    def test_nobody_gets_in_without_a_login_or_with_home_assistants_headers(self):
        for who in ({}, {'Remote-User': ' '}, {'Remote-User': 'x' * 201}, {'X-Remote-User-Id': 'ann', 'X-Remote-User-Groups': 'system-admin'}): self.assertEqual(self.call('GET', '/', who=who)[0], 403, who)

    def test_what_a_proxy_writes_for_something_it_does_not_know_is_not_a_login(self):
        """Traefik's plugins fill a template. Everybody whose user name is missing would share one login."""
        self.assertEqual(self.call('GET', '/', who={'Remote-User': '<no value>', 'Remote-Groups': 'admins'})[0], 403)
        self.assertEqual(self.call('GET', '/api/settings', who={**BEN, 'Remote-Name': '<no value>', 'Remote-Groups': '<no value>'})[1]['you'], {'id': 'ben', 'name': 'ben', 'admin': False})

    def test_nobody_gets_in_from_elsewhere(self):
        with mock.patch.object(standalone.Proxy, 'trusts', lambda *_: False): code, doc = self.call('GET', '/', who=ANN); health = self.call('GET', '/health', who={})[0]
        self.assertEqual((code, health), (403, 200)); self.assertIn('https://books.example.com', doc['error'])

    def test_a_login_that_is_there_twice_is_refused(self):
        """A proxy that adds its header to the one a visitor sent, instead of replacing it."""
        for name in ('Remote-User', 'Remote-Groups'):
            with socket.create_connection(('127.0.0.1', self.ports[0]), timeout=5) as s:
                s.sendall(f'GET / HTTP/1.0\r\nRemote-User: ann\r\n{name}: admins\r\n{name}: ben\r\n\r\n'.encode()); self.assertIn(b' 403 ', s.recv(200))

    def test_another_site_cannot_change_anything(self):
        change = {'changes': {'A1': {'status': 'dropped'}}}
        for origin, code in (('https://evil.example.com', 403), ('null', 403), ('http://books.example.com', 403), ('https://books.example.com', 200)):
            self.assertEqual(self.call('PATCH', '/api/state/ann', change, {**ANN, 'Origin': origin})[0], code, origin)
        self.assertEqual(self.call('POST', '/api/database', b'x', {**ANN, 'Origin': 'https://evil.example.com'})[0], 403)

    def test_only_logins_of_the_proxy_can_be_chosen(self):
        settings.keep_users(self.data, {'users': [{'id': 'f00', 'name': 'From Home Assistant'}]}); self.call('GET', '/', who=BEN)
        doc = self.call('GET', '/api/settings', who=ANN)[1]
        self.assertEqual(doc['users'], [{'id': 'ann', 'name': 'Ann A.'}, {'id': 'ben', 'name': 'ben'}]); self.assertFalse(doc['all_users']); self.assertTrue(doc['proxied'])

    def test_the_shelf_knows_it_and_keeps_its_single_books(self):
        page = self.call('GET', '/', who=ANN)[1]; self.assertIn('"proxied":true', page); self.assertIn('"standalone":[]', page)


class OtherHeaders(Web):
    def setUp(self): environment(self, USER_HEADER='X-authentik-username', NAME_HEADER='X-authentik-name', GROUPS_HEADER='X-authentik-groups', ADMIN_USERS='kim'); super().setUp()

    def test_they_have_other_names_and_another_mark_between_groups(self):
        you = lambda **h: self.call('GET', '/api/settings', who={f'X-authentik-{k}': v for k, v in h.items()})[1]['you']
        self.assertEqual(you(username='ann', name='Ann', groups='users|admins'), {'id': 'ann', 'name': 'Ann', 'admin': True})
        self.assertFalse(you(username='ben', groups='not-admins')['admin']); self.assertTrue(you(username='kim')['admin'])
        self.assertEqual(self.call('GET', '/', who=ANN)[0], 403)


class Moving(Case):
    def test_the_logins_of_the_other_installation_do_not_come_along(self):
        db.put(self.data, 'users', {'old-id': 'Ann at home'}); settings.keep_users(self.data, {'users': [{'id': 'old-id', 'name': 'Ann at home'}]}); marks.set_person(self.data, 'ann', user='old-id')
        body = db.path(self.data).read_bytes()
        with tempfile.TemporaryDirectory() as d:
            new = Path(d); (new / 'marks').mkdir(); db.put(new, 'users', {'ann': 'Ann'}); upload.take(new, body)
            with mock.patch('builtins.print'): upload.swap(new)
            self.assertEqual(db.table(new, 'users'), {'ann': 'Ann'}); self.assertFalse(db.read(new, 'ha_users')); self.assertEqual([p['user'] for p in marks.people(new)], [None, None])


class Documented(unittest.TestCase):
    def test_every_setting_is_in_the_documentation_and_the_other_way_round(self):
        import re
        text = (ROOT / 'docs' / 'standalone.md').read_text(); told = set(re.findall(r'^\| `([A-Z_]+)`', text, re.M))
        self.assertEqual(told, set(standalone.SETTINGS))

    def test_home_assistant_and_standalone_have_the_same_options(self):
        import re
        block = re.search(r'^options:\n(.*?)^schema:', (APP / 'config.yaml').read_text(), re.M | re.S)[1]
        self.assertEqual(set(re.findall(r'^  (\w+):', block, re.M)), set(standalone.OPTIONS))


if __name__ == '__main__': unittest.main()
