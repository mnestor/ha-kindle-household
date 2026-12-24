"""The commands the timers start: which steps they take, in what order, and what a lost sign-in leaves behind."""
import json, subprocess, sys, unittest
from pathlib import Path
from unittest import mock
from files import Case
from shelves import accounts, cli, db, marks, progress


class Steps(Case):
    def setUp(self):
        super().setUp(); self.did, self.rc = [], {}
        def ran(command, **how):
            self.assertEqual(command[:3], [sys.executable, '-m', 'shelves']); self.did.append(command[5:])
            return mock.Mock(returncode=self.rc.get(command[5], 0))
        p = mock.patch.object(cli.subprocess, 'run', ran); p.start(); self.addCleanup(p.stop)

    def test_the_weekly_run_takes_every_step_and_then_mails(self):
        accounts.note(self.data, 'ann', False, 'old'); self.command('weekly')
        self.assertEqual([s[0] for s in self.did], ['sync', 'devices', 'covers', 'rebuild', 'enrich', 'rebuild', 'collections', 'mail-changes']); self.assertEqual(progress.show(self.data)['state'], 'done'); self.assertTrue(accounts.load(self.data)['ann']['ok'])
        self.assertEqual((self.did[-1][1:], self.code), (['--rc', '0'], 0))

    def test_a_lost_sign_in_stops_it_and_is_said(self):
        self.rc = {'sync': 3}; self.command('weekly')
        self.assertEqual((self.did, self.code), ([['sync'], ['mail-changes', '--rc', '3']], 3)); self.assertEqual(progress.show(self.data)['why'], 'signin'); self.assertFalse(accounts.load(self.data)['ann']['ok'])

    def test_new_books_asked_for_on_a_page(self):
        db.write(self.data, 'last_quick', {'new': 1}); marks.ask(self.data, marks.BOOKS); self.command('now')
        self.assertEqual(self.did, [['sync', '--quick'], ['devices'], ['covers', '--limit', '12'], ['places'], ['rebuild'], ['collections', '--weekly', '--known']])
        self.assertEqual(marks.kindle(self.data)['state'], 'done')


class Program(Case):
    def test_it_starts_as_a_program_and_every_step_is_one_of_its_commands(self):
        run = lambda *a: subprocess.run([sys.executable, '-m', 'shelves', '--data', str(self.data), *a], cwd=Path(cli.__file__).parent.parent, capture_output=True, text=True, check=True).stdout
        db.write(self.data, 'device_names', {'D1': "Ben's Kindle"}); self.assertEqual(json.loads(run('show', 'device_names')), {'D1': "Ben's Kindle"})
        self.assertLessEqual({'sync', 'devices', 'covers', 'enrich', 'rebuild', 'collections', 'mail-changes', 'places', 'return'}, set(cli.COMMANDS))


if __name__ == '__main__': unittest.main()
