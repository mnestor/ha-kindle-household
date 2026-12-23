"""What runs when."""
import datetime as dt, json, unittest
from files import Case
from shelves import app, db, hardcover, mail_releases, marks, progress


class Process:
    def __init__(self): self.returncode = None
    def poll(self): return self.returncode


class Runs(Case):
    def setUp(self):
        super().setUp(); self.t = dt.datetime(2026, 12, 21, 12, 0); self.started = []   # a Monday
        (self.data / 'device.json').write_text('{}'); self.new()

    def new(self): self.app = app.App(self.data, self.start, lambda: self.t); self.go()
    def start(self, command): self.started.append(command[5:]); p = Process(); self.last = p; return p
    def go(self, **wait):
        """What is started, each ended before the next look."""
        self.t += dt.timedelta(**wait); self.started = []
        for _ in range(6):
            self.app.step()
            for _, p in self.app.running.values(): p.returncode = 0
        return self.started

    def test_the_clock(self):
        self.assertEqual(self.go(hours=18), [['keepalive']]); self.assertEqual(self.go(hours=2), [['mail-releases']]); self.assertEqual(self.go(hours=1), [])
        self.assertEqual(self.go(days=1), [['keepalive'], ['mail-releases'], ['weekly']])   # Wednesday

    def options(self, **o): (self.data / 'options.json').write_text(json.dumps(o)); self.new()

    def test_the_times_come_from_the_app_configuration(self):
        self.options(sync_day='tuesday', sync_time='21:30', check_time='5:15', release_mail_time='09:00')
        self.assertEqual(self.go(hours=17), []); self.assertEqual(self.go(minutes=15), [['keepalive']]); self.assertEqual(self.go(hours=4), [['mail-releases']])   # Tuesday 9:15
        self.assertEqual(self.go(hours=12), []); self.assertEqual(self.go(minutes=15), [['weekly']]); self.assertEqual(db.read(self.data, 'schedule')['times']['weekly'], [1, 21, 30])

    def test_another_time_starts_nothing_at_once(self):
        self.go(days=4); self.options(sync_day='thursday'); self.assertEqual(self.started, [['rebuild']] if ['rebuild'] in self.started else [])   # yesterday, by the new clock
        self.assertNotIn(['weekly'], self.go(days=1)); self.assertIn(['weekly'], self.go(days=5))

    def test_the_pages_know_whether_there_is_a_hardcover_token_but_not_the_token(self):
        self.options(hardcover_token='tok-1'); self.assertEqual(db.read(self.data, 'hardcover'), {'set': True})
        db.write(self.data, 'hardcover', {'set': True, 'at': '2026-12-23T08:20:00+00:00'})
        self.options(hardcover_token='tok-1'); self.assertIn('at', db.read(self.data, 'hardcover'))
        self.options(hardcover_token=' '); self.assertFalse(db.read(self.data, 'hardcover')['set'])

    def test_the_mail_server_comes_from_the_app_configuration(self):
        self.assertIsNone(mail_releases.server(self.data))
        self.options(mail_server=' mail.example.com ', mail_port=587, mail_security='starttls', mail_from='kindle@example.com', mail_to='ann@example.com', mail_user='k', mail_password='pw')
        db.write(self.data, 'options', {'link': 'http://ha.example.com/x'})
        self.assertEqual(mail_releases.server(self.data), {'host': 'mail.example.com', 'port': 587, 'security': 'starttls', 'from': 'kindle@example.com', 'to': 'ann@example.com', 'user': 'k', 'password': 'pw', 'link': 'http://ha.example.com/x'})
        self.options(mail_port=25, mail_security='none'); self.assertIsNone(mail_releases.server(self.data))   # taken out again
        self.assertNotIn('pw', str(db.read(self.data, 'mail')))
        self.options(mail_server='', mail_from='', mail_to='', mail_user='', mail_password='', hardcover_token=''); self.assertIsNone(mail_releases.server(self.data)); self.assertFalse(hardcover.sign_in(self.data))   # as a new installation has them

    def test_what_was_missed_is_done_once(self):
        self.t += dt.timedelta(days=20); self.new(); self.assertEqual(sorted(s[0] for s in self.started if s != ['rebuild']), ['keepalive', 'mail-releases', 'weekly']); self.assertEqual(self.go(), [])

    def test_a_new_installation_does_nothing_until_an_account_is_connected(self):
        (self.data / 'device.json').unlink(); self.assertEqual(self.go(days=8), [['mail-releases']])
        (self.data / 'device.json').write_text('{}'); marks.ask(self.data, marks.FULL); self.assertEqual(self.go(), [['weekly']])

    def test_a_first_read_that_was_cut_off_starts_again(self):
        marks.ask(self.data, marks.FULL); self.assertEqual(self.go(), [['weekly']]); self.new(); self.assertIn(['weekly'], self.started)
        db.put(self.data, 'pages', {'ann': {}}); self.new(); self.assertIn(['weekly'], self.started)   # a shelf is there long before the end
        db.write(self.data, 'series_weekly', {'series': []}); self.new(); self.assertNotIn(['weekly'], self.started)

    def test_a_sync_that_was_killed_is_not_said_to_go_on(self):
        db.write(self.data, 'series_weekly', {'series': []}); progress.start(self.data); self.new(); self.assertEqual(progress.show(self.data)['state'], 'failed')
        marks.ask(self.data, marks.FULL); self.app.step(); progress.start(self.data); self.last.returncode = -9; self.app.step(); self.assertEqual(progress.show(self.data)['state'], 'failed')

    def test_what_pages_ask_for(self):
        marks.ask(self.data, marks.KINDLE); self.assertEqual(self.go(), [['now']])   # once, also when it broke and noted nothing
        db.write(self.data, 'now', {'done': {'marks': marks.asked(self.data, marks.KINDLE)}}); self.assertEqual(self.go(), [])
        marks.ask(self.data, marks.REBUILD); self.assertEqual(self.go(), [['rebuild', '--asked']])

    def test_one_at_a_time_but_connecting_does_not_wait(self):
        marks.ask(self.data, marks.FULL); self.app.step(); weekly = self.last; self.started = []
        marks.ask(self.data, marks.BOOKS); marks.ask(self.data, marks.REBUILD); marks.ask(self.data, marks.CONNECT, person='ann', do='start', id='1'); self.app.step()
        self.assertEqual(self.started, [['connect']])
        marks.ask(self.data, marks.CONNECT, person='ann', do='confirm', id='1'); self.app.step(); self.last.returncode = 0; self.app.step(); self.assertEqual(self.started, [['connect']])
        weekly.returncode = 0; self.app.step(); self.assertEqual(self.started[1], ['now'])

    def test_a_new_database_waits_until_everything_is_idle(self):
        marks.ask(self.data, marks.FULL); self.app.step(); weekly = self.last; self.started = []
        file = db.path(self.data).with_name('upload.db'); file.write_text('x'); marks.ask(self.data, marks.BOOKS); self.app.step(); self.assertEqual(self.started, [])
        weekly.returncode = 0; self.app.step(); self.assertEqual(self.started, [['swap']]); file.unlink(); self.last.returncode = 0; self.app.step(); self.assertIn(['now'], self.started)

    def test_a_restart_does_not_repeat_an_old_connect(self):
        marks.ask(self.data, marks.CONNECT, person='ann', do='start', id='1'); self.new(); self.assertNotIn(['connect'], self.started)

    def test_the_key_stays_the_same_and_private(self):
        self.assertEqual(app.key(self.data), app.key(self.data)); self.assertEqual((self.data / 'integration.key').stat().st_mode & 0o777, 0o600)


if __name__ == '__main__': unittest.main()
