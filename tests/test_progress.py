"""The shelves are there from the first minutes of a sync, and say what is still missing."""
import unittest
from unittest import mock
from files import Case, readers
from shelves import accounts, amazon, counts, db, marks, pages, progress, series, sync
from test_now import answer, group, node


class Fill(Case):
    """A first sync, with a look at the pages each time Amazon is asked for something."""
    def setUp(self):
        super().setUp(); self.seen = []; accounts.note(self.data, 'ann', True)
        def look(what, result):
            def ask(s, *a): self.seen.append((what, progress.show(self.data), self.kinds())); return result(*a)
            return ask
        def content(s, names): return {'own': [{'a': 'a1', 't': 'a1', 'ot': 'Purchase', 'rs': None, 'st': 'Active', 'd': 'January 1, 2026', 'dev': []}], 'devmap': {}, 'unknown_devices': []}
        fakes = dict(library=lambda s, csrf, grouped: [group('S1', 1), group('S2', 1)] if grouped else [node('a1', 'One'), node('b1', 'Two')],
                     series_books=lambda s, csrf, sid: answer(sid, {'S1': 'One', 'S2': 'Two'}[sid], {'S1': 'a1', 'S2': 'b1'}[sid]), content=content, Session=mock.Mock, yourbooks_csrf=lambda s: 'x', PAUSE=0,
                     series_page=look('series', lambda sid: {'title': sid, 'count': 2, 'pre': [], 'items': []}), product_genre=look('genre', lambda a: {'r': [], 'c': []}))
        for name, f in fakes.items(): p = mock.patch.object(amazon, name, f); p.start(); self.addCleanup(p.stop)
        p = mock.patch.object(sync, 'EVERY', 0); p.start(); self.addCleanup(p.stop)
        marks.change(self.data, 'ann', {'S1': readers('ann'), 'S2': readers('ann')})

    def kinds(self):
        page = db.table(self.data, 'pages').get('ann')
        return page and {s['t']: s['st'] for s in page['series']}

    def test_everything_is_on_the_shelf_before_the_series_are_looked_up(self):
        progress.start(self.data); self.command('sync')
        what, how, kinds = self.seen[0]
        self.assertEqual((what, kinds), ('series', {'One': 'wait', 'Two': 'wait'}))   # nobody can say yet what comes next
        self.assertEqual((how['state'], how['stage'], how['done'], how['total'], how['first']), ('running', 'series', 0, 2, True))
        self.assertEqual(self.seen[1][2], {'One': 'next', 'Two': 'wait'}); self.assertGreater(self.seen[1][1]['drawn'], how['drawn'])
        what, how, kinds = self.seen[2]; self.assertEqual((what, how['stage'], kinds), ('genre', 'genres', {'One': 'next', 'Two': 'next'}))

    def test_only_what_is_new_waits_in_a_later_sync(self):
        progress.start(self.data); self.command('sync'); progress.done(self.data); self.seen.clear()
        with self.assertRaises(KeyError), db.connect(self.data) as c: c.execute("DELETE FROM entries WHERE name='series_pages' AND key='S2'"); raise KeyError
        progress.start(self.data); self.command('sync'); self.assertEqual(self.seen[0][2], {'One': 'next', 'Two': 'wait'}); self.assertFalse(self.seen[0][1]['first'])

    def test_nothing_waits_when_no_sync_is_going_on(self):
        progress.start(self.data); self.command('sync'); progress.done(self.data)
        with db.connect(self.data) as c: c.execute("DELETE FROM entries WHERE name='series_pages'")
        self.command('rebuild'); self.assertNotIn('wait', self.kinds().values())

    def test_the_weekly_news_is_measured_against_last_week_and_not_against_a_half_filled_shelf(self):
        progress.start(self.data); self.command('sync'); progress.done(self.data)
        last = self.read('series-weekly.json'); last['series'] = [s for s in last['series'] if s['t'] != 'Two']; self.write('series-weekly.json', last)
        progress.start(self.data); self.command('sync'); self.assertEqual([s['title'] for s in self.read('changes.json')['new_series']], ['Two'])

    def test_a_first_sync_that_broke_leaves_no_baseline_for_the_news(self):
        progress.start(self.data)
        with mock.patch.object(amazon, 'product_genre', side_effect=amazon.NotSignedIn('x')): self.command('sync')
        self.assertIsNone(self.read('series-weekly.json')); self.command('sync', '--quick'); self.assertIsNone(self.read('series-weekly.json'))


class Show(Case):
    def test_how_it_stands_in_every_state(self):
        show = lambda: progress.show(self.data)
        self.assertEqual(show()['state'], 'idle'); accounts.note(self.data, 'ann', True); self.assertEqual((show()['state'], show()['first']), ('running', True))   # connected, and about to start
        progress.start(self.data); self.assertEqual((show()['state'], show()['stage']), ('running', 'library'))
        progress.at(self.data, 'series', 3, 9); self.assertEqual((show()['stage'], show()['done'], show()['total']), ('series', 3, 9))
        progress.failed(self.data, 'signin'); self.assertEqual((show()['state'], show()['why'], show()['first']), ('failed', 'signin', True))
        progress.start(self.data); progress.done(self.data); self.assertEqual(show()['state'], 'done')

    def test_a_sync_by_hand_that_nobody_announced_says_nothing(self):
        progress.at(self.data, 'series', 3, 9); self.assertEqual(progress.show(self.data)['state'], 'idle')

    def test_connecting_again_ends_a_lost_sign_in_and_nothing_else(self):
        progress.start(self.data); progress.reconnected(self.data); self.assertEqual(progress.show(self.data)['state'], 'running')
        progress.failed(self.data, 'broken'); progress.reconnected(self.data); self.assertEqual(progress.show(self.data)['why'], 'broken')
        progress.failed(self.data, 'signin'); progress.reconnected(self.data); self.assertEqual((progress.show(self.data)['state'], progress.show(self.data)['why']), ('idle', ''))

    def test_again_only_after_a_first_time_that_broke(self):
        asked = lambda: marks.asked(self.data, marks.FULL)
        progress.start(self.data); progress.again(self.data); self.assertFalse(asked()); progress.failed(self.data, 'signin'); progress.again(self.data); self.assertFalse(asked())
        progress.failed(self.data, 'broken'); progress.again(self.data); self.assertTrue(asked()); self.assertEqual(progress.show(self.data)['state'], 'running')

    def test_a_shelf_opens_before_it_has_books_once_somebody_connected(self):
        self.assertIsNone(pages.shelf_page(self.data, 'ann', 'ann')); accounts.note(self.data, 'ann', True)
        html = pages.shelf_page(self.data, 'ann', 'ann'); self.assertIn('"standalone":[]', html); self.assertIn('"stage":"library"', html)
        self.assertIn('"hardcover":false', html); db.write(self.data, 'hardcover', {'set': True}); self.assertIn('"hardcover":true', pages.shelf_page(self.data, 'ann', 'ann'))
        self.assertIn('"owner":"ben"', pages.shelf_page(self.data, 'ben', 'ben'))   # the books come from the first account

    def test_a_shelf_from_an_older_copy_opens_too(self):
        accounts.note(self.data, 'ann', True)
        db.put(self.data, 'pages', {'ann': {'owner': 'Ann', 'total': 0, 'exported': '', 'series': [], 'standalone': [], 'recs': [], 'dead': {}}})   # it wrote the name there
        self.assertIn('"owner":"ann"', pages.shelf_page(self.data, 'ann', 'ann'))

    def test_settings_has_the_same_menu_as_the_shelves(self):
        for name in ('tracker', 'settings'):
            page = pages.template(name)
            for part in ('<nav class="menu" id="menu"', 'id="views"', 'id="scrim"', 'id="menu-open"', 'function menuDrawer('): self.assertIn(part, page, name)
            self.assertNotIn('__MENU__', page)

    def test_the_shelf_knows_whose_sign_in_was_lost(self):
        accounts.note(self.data, 'ann', True); accounts.note(self.data, 'ben', False)
        db.put(self.data, 'pages', {'ann': {'owner': 'ann', 'total': 0, 'exported': '', 'series': [], 'standalone': [], 'recs': [], 'dead': {}}})
        self.assertIn('"lost":["ben"]', pages.shelf_page(self.data, 'ann', 'ann'))

    def test_a_series_that_is_not_looked_up_claims_nothing_in_home_assistant_either(self):
        s = {'k': 'S', 'hi': 2, 'n': 5, 'pos': {'1': 'P', '2': 'P'}, 'pre': {}, 'st': 'wait', 'books': []}
        self.assertEqual([counts.series_kind(s, m, ['ann'], 'ann') for m in ({}, {'on': 2}, {'on': 1}, {'status': 'paused'})], ['unknown', 'unknown', 'next', 'paused'])   # book 2 is there


if __name__ == '__main__': unittest.main()
