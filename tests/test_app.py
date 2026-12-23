"""What runs when."""
import datetime as dt, json, unittest
from files import Case
from shelves import app, db, marks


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

    def test_what_was_missed_is_done_once(self):
        self.t += dt.timedelta(days=20); self.new(); self.assertEqual(sorted(s[0] for s in self.started if s != ['rebuild']), ['keepalive', 'mail-releases', 'weekly']); self.assertEqual(self.go(), [])

    def test_a_new_installation_does_nothing_until_an_account_is_connected(self):
        (self.data / 'device.json').unlink(); self.assertEqual(self.go(days=8), [['mail-releases']])
        (self.data / 'device.json').write_text('{}'); marks.ask(self.data, marks.FULL); self.assertEqual(self.go(), [['weekly']]); self.new(); self.assertNotIn(['weekly'], self.started)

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
