"""The readers' pages and the mails, made from the marks and the last look at Amazon."""
import datetime, io, unittest
from contextlib import redirect_stdout
from files import Case, readers
from shelves import covers, db, marks, places, shelf


def series(k, **kw):
    return {'k': k, 't': 'Series ' + k, 'au': 'Author', 'n': 2, 'hi': 1, 'have': 1, 'st': 'caught',
            'books': [{'a': 'B' + k, 'p': 1, 't': 'Book', 'd': '2026-01-01'}], **kw}


class Scripts(Case):
    def test_split_moves_a_series_to_its_owner(self):
        self.write('series', {'exported': '2026-12-16', 'total': 2, 'series': [series('A1'), series('A2')], 'standalone': []})
        self.write('devices', {'own': [], 'devmap': {}, 'unknown_devices': []})
        for f in ('genres', 'device_names'): self.write(f, {})
        self.write('genre_reps', []); self.write('shared_series', [])
        marks.change(self.data, 'ann', {'A1': readers('ben'), 'A2': readers('ann')})
        with redirect_stdout(io.StringIO()): shelf.run(self.data)
        keys = lambda n: [s['k'] for s in self.page_of(n)['series']]
        self.assertEqual((keys('ann'), keys('ben')), (['A2'], ['A1']))

    def split(self, new_series=(), new_books=(), own=(), keep=()):
        self.write('series', {'exported': '2026-12-16', 'total': 2, 'series': [series('A1'), *new_series], 'standalone': list(new_books)})
        self.write('devices', {'own': list(own), 'devmap': {}, 'unknown_devices': []})
        for f, empty in {'genres': {}, 'covers': {}, 'genre_reps': []}.items():
            if f not in keep: self.write(f, empty)
        self.write('shared_series', [])
        with redirect_stdout(io.StringIO()): shelf.run(self.data)
        return {n: self.page_of(n) for n in ('ann', 'ben')}

    def unfiled(self, doc): return [s['k'] for s in doc['series'] if s.get('uf')] + [b['a'] for b in doc['standalone'] if b.get('uf')]

    BOOK = {'a': 'BNEW', 't': 'Alone', 'au': '', 'st': 'P', 'd': '2026-12-20'}
    ON_BENS_KINDLE = {'a': 'BN1', 't': 'x', 'ot': 'Purchase', 'rs': '', 'dev': ['KINDLEOFBEN']}

    def test_everything_without_an_owner_is_unfiled_on_both_shelves(self):
        marks.change(self.data, 'ann', {'A2': readers('ann', 'ben')})
        got = self.split([series('A2'), series('N1')], [self.BOOK], own=[self.ON_BENS_KINDLE])
        self.assertEqual([self.unfiled(got[n]) for n in ('ann', 'ben')], [['A1', 'N1', 'BNEW']] * 2)
        self.assertEqual([{s['k'] for s in got[n]['series'] if s.get('had')} for n in ('ann', 'ben')], [{'N1'}] * 2)

    def test_the_read_flag_still_counts_on_an_unfiled_series_ben_never_had(self):
        read = lambda a: {'a': a, 't': 'x', 'ot': 'Purchase', 'rs': 'READ', 'dev': []}
        got = self.split([series('N1')], own=[read('BA1'), dict(read('BN1'), dev=self.ON_BENS_KINDLE['dev'])])
        self.assertEqual({s['k']: s.get('rt') for s in got['ann']['series']}, {'A1': 1, 'N1': None})

    def test_places_are_on_anns_page_only_and_not_for_read_books(self):
        places.keep(self.data, 'ann', {'BA1': [['2026-12-23', 100]], 'BA2': [['2026-12-23', 5]], 'BNEW': [['2026-12-22', 7], ['2026-12-23', 9]]})
        marks.change(self.data, 'ann', {'A1': readers('ann', 'ben'), 'BNEW': readers('ann', 'ben')})
        got = self.split(new_books=[self.BOOK], own=[{'a': 'BA2', 't': 'x', 'ot': 'Purchase', 'rs': 'READ', 'dev': []}])
        at = {n: {b['a']: b['at'] for b in [*[b for s in got[n]['series'] for b in s['books']], *got[n]['standalone']] if 'at' in b} for n in got}
        self.assertEqual(at['ben'], {}); self.assertEqual(at['ann']['BNEW'], {'l': 9, 'd': '2026-12-23'}); self.assertNotIn('BA2', at['ann'])

    def test_unfiled_says_ben_reads_it_only_when_it_is_on_their_kindle(self):
        got = self.split([series('N1'), series('N2')], own=[self.ON_BENS_KINDLE])
        self.assertEqual({s['k']: bool(s.get('others')) for s in got['ann']['series'] if s.get('uf')}, {'A1': False, 'N1': True, 'N2': False})

    def test_a_book_listed_twice_is_shown_once_with_its_newest_entry(self):
        got = self.split([], [self.BOOK, dict(self.BOOK, d='2025-01-01')])
        self.assertEqual([[b['d'] for b in got[n]['standalone']] for n in ('ann', 'ben')], [['2026-12-20']] * 2)

    def test_filing_puts_them_on_that_shelf_only(self):
        marks.change(self.data, 'ann', {'N1': readers('ben'), 'BNEW': readers('ann')})
        marks.change(self.data, 'ann', {'A1': readers('ann')})
        got = self.split([series('N1')], [self.BOOK])
        self.assertEqual([[s['k'] for s in got[n]['series']] + [b['a'] for b in got[n]['standalone']] for n in ('ann', 'ben')],
                         [['A1', 'BNEW'], ['N1']])
        self.assertEqual(self.unfiled(got['ann']) + self.unfiled(got['ben']), [])

    def test_every_loan_is_on_both_pages_because_the_account_has_one_limit(self):
        marks.change(self.data, 'ann', {'A1': readers('ann'), 'N1': readers('ben'), 'BNEW': readers('ben'), 'N2': readers('ben')})
        lent = series('N1'); lent['books'][0]['st'] = 'A'
        got = self.split([lent, series('N2')], [dict(self.BOOK, st='A')])
        self.assertEqual([[s['k'] for s in got[n]['lent']['series']] + [b['a'] for b in got[n]['lent']['standalone']] for n in ('ann', 'ben')], [['N1', 'BNEW'], []])
        self.assertEqual([[s['k'] for s in self.elsewhere(n)['series']] for n in ('ann', 'ben')], [['N2'], ['A1']])   # what the search finds besides
        self.assertEqual([s['k'] for s in got['ann']['series']], ['A1'])   # still not on that shelf

    def elsewhere(self, person): return db.table(self.data, 'elsewhere')[person]

    def test_a_filed_book_that_becomes_a_series_keeps_its_owner(self):
        marks.change(self.data, 'ann', {'BN1': readers('ben')})
        marks.change(self.data, 'ann', {'A1': readers('ann')})
        got = self.split([series('N1')])
        self.assertEqual([[s['k'] for s in got[n]['series']] for n in ('ann', 'ben')], [['A1'], ['N1']])

    def test_new_book_from_bens_own_account_is_unfiled(self):
        got = self.split(own=[{'a': 'BSH', 't': 'Shared', 'ot': 'Sharing', 'rs': '', 'dev': []}])
        self.assertEqual([self.unfiled(got[n]) for n in ('ann', 'ben')], [['A1', 'BSH']] * 2)

    def test_rebuild_does_nothing_before_the_first_sync(self):
        self.assertEqual(self.command('rebuild'), '')

    def test_split_uses_series_page_covers_and_the_newest_book_without_numbers(self):
        self.write('series_pages', {'A1': {'items': [{'num': '1', 'asin': 'BA1', 'img': 'one'}]}})
        self.write('covers', {'BX': {'img': 'newest', 'at': '2026-10-12'}})
        odd = series('N1'); odd['books'] = [{'a': 'BO', 'p': None, 't': 'x', 'd': '2026-01-01'}, {'a': 'BX', 'p': None, 't': 'y', 'd': '2026-02-01'}]
        got = self.split([odd], keep=('covers',))
        self.assertEqual({s['k']: s.get('cv') for s in got['ann']['series']}, {'A1': {'1': 'one'}, 'N1': {'*': 'newest'}})

    def test_split_adds_synopses_and_each_readers_recommendations(self):
        self.write('synopses', {'BA1': {'text': 'About A1'}, 'BNEW': {'text': 'word ' * 400}, 'BN1': {'text': None}})
        self.write('recommendations', {'ann': [{'k': 'hc-1', 't': 'New', 'a': 'BZ'}, {'k': 'hc-2', 't': 'Bought since', 'a': 'BN1'}], 'ben': []})
        got = self.split([series('N1')], [self.BOOK])
        for n in ('ann', 'ben'):
            self.assertEqual({s['k']: s.get('sy') for s in got[n]['series']}, {'A1': 'About A1', 'N1': None})
            self.assertTrue(got[n]['standalone'][0]['sy'].endswith('word…'))
        self.assertEqual([[r['k'] for r in got[n]['recs']] for n in ('ann', 'ben')], [['hc-1'], []])

    def test_hardcover_gives_a_genre_only_where_there_is_none(self):
        self.write('hardcover_genres', {'BA1': [['Romance', 9]], 'BN1': [['LitRPG', 4]], '162': [['Fiction', 40], ['Fantasy', 30], ['Romance', 2]]})
        self.write('genres', {'BA1': {'r': ['Space Opera'], 'c': []}})
        self.write('genre_reps', [['A1', 'BA1']])
        got = self.split([series('N1')], [self.PRINT, self.KINDLE, self.BOOK], keep=('genres', 'genre_reps'))['ann']
        self.assertEqual({s['k']: s.get('g') for s in got['series']}, {'A1': 'Space Opera', 'N1': 'LitRPG'})
        self.assertEqual({b['a']: b.get('g') for b in got['standalone']}, {'BK': 'Fantasy', 'BNEW': None})   # by its print edition; two of 40 do not make it a romance
        self.assertEqual(next(b for b in got['standalone'] if b['a'] == 'BK')['cats'], ['Fiction', 'Fantasy'])

    KINDLE = {'a': 'BK', 't': 'Keto: Slow Cooking', 'au': 'Amy Ramos', 'st': 'R', 'd': '2017-01-01'}
    PRINT = {'a': '162', 't': 'Keto - Slow cooking', 'au': 'Amy  Ramos, Someone', 'st': 'P', 'bd': 'H', 'd': '2018-01-01'}

    def test_editions_of_a_book_are_one_entry(self):
        self.write('synopses', {'162': {'text': 'About it', 'at': '2026-12-21'}})
        got = self.split([], [self.PRINT, self.KINDLE], own=[{'a': '162', 't': 'x', 'ot': 'Purchase', 'rs': 'READ', 'dev': []}])
        for n in ('ann', 'ben'):
            self.assertEqual(got[n]['standalone'], [{'a': 'BK', 't': 'Keto: Slow Cooking', 'au': 'Amy Ramos', 'st': 'R', 'd': '2018-01-01', 'read': 1,
                                                     'also': ['162'], 'f': ['Kindle', 'print'], 'uf': 1, 'sy': 'About it'}])

    def test_an_audiobook_with_its_publisher_in_the_title_is_an_edition(self):
        audio = lambda a, t: {'a': a, 't': t, 'au': 'Amy Ramos, Jo Reader, Tantor Audio', 'st': 'R', 'bd': 'A', 'd': '2017-01-01'}
        got = self.split([], [audio('A1', 'Keto: Slow Cooking [Tantor]'), self.KINDLE, audio('A2', 'Keto: Slow Cooking')])['ann']['standalone']
        self.assertEqual([(b['a'], b['t'], sorted(b['also']), b['f']) for b in got], [('BK', 'Keto: Slow Cooking', ['A1', 'A2'], ['Kindle', 'audio'])])
        for other in ('[Volume 2]', '[Dramatized]', '[Tan]'):   # says something about the book, or nobody named there
            self.assertEqual(len(self.split([], [audio('A1', 'Keto: Slow Cooking ' + other), self.KINDLE])['ann']['standalone']), 2, other)

    def test_an_owner_set_on_one_edition_counts_for_the_book(self):
        marks.change(self.data, 'ann', {'162': readers('ann')})
        got = self.split([], [self.PRINT, self.KINDLE])
        self.assertEqual([(b['a'], b['by'], b['oi']) for b in got['ann']['standalone']], [('BK', ['ann'], 1)])
        self.assertEqual(got['ben']['standalone'], [])

    def test_editions_filed_with_different_readers_stay_apart(self):
        marks.change(self.data, 'ann', {'162': readers('ann'), 'BK': readers('ben')})
        got = self.split([], [self.PRINT, self.KINDLE])
        self.assertEqual([[b['a'] for b in got[n]['standalone']] for n in ('ann', 'ben')], [['162'], ['BK']])

    def test_other_volumes_and_books_without_an_author_are_not_editions(self):
        books = [dict(self.KINDLE, a='V1', t='Box: Vol 1-3'), dict(self.KINDLE, a='V2', t='Box: Vol 1-5'), dict(self.KINDLE, a='N1', au=''), dict(self.PRINT, a='N2', au='')]
        self.assertEqual(len(self.split([], books)['ann']['standalone']), 4)

    def test_split_lists_the_books_amazon_no_longer_has(self):
        self.write('synopses', {'BA1': {'text': None, 'at': '2026-12-21', 'gone': True}})
        self.write('covers', {'BNEW': {'img': None, 'at': '2026-12-21', 'gone': True}, 'BZ': {'img': None, 'at': '2026-12-21', 'gone': False}})
        self.write('hardcover_links', {'BA1': {'slug': 'a-one', 'at': '2026-12-21'}, 'BNEW': {'slug': None, 'at': '2026-12-21'}})
        got = self.split([], [self.BOOK], keep=('covers',))
        for n in ('ann', 'ben'): self.assertEqual(got[n]['dead'], {'BA1': 'a-one', 'BNEW': None})

    def test_the_weekly_mail_says_when_covers_are_broken(self):
        self.write('changes', {}); self.write('last_sync', {})
        run = lambda: self.command('mail-changes', '--dry-run')
        self.assertIn('nothing changed', run())
        (self.data / 'covers-broken.txt').write_text('x')
        self.assertIn('covers cannot be fetched', run())
        (self.data / 'hardcover-broken.txt').write_text('x')
        self.assertIn('Hardcover did not answer', run())
        (self.data / 'collections-broken.txt').write_text('x')
        self.assertIn('Kindle collections could not', run())

    def test_a_mail_about_a_failure_says_what_to_do_in_plain_words(self):
        self.write('last_sync', {'error': 'HTTP Error 503'})
        lost, broken = (self.command('mail-changes', '--dry-run', '--rc', rc) for rc in ('3', '1'))
        for out in (lost, broken):
            self.assertTrue(out.startswith('Kindle household: ')); self.assertNotRegex(out, r'rc=|FAILED|exited'); self.assertIn('HTTP Error 503', out); self.assertIn('stays as it is', out)
        self.assertRegex(lost, 'Settings'); self.assertRegex(broken, 'Get new books')

    def test_no_release_mail_for_unfiled_or_the_other_readers_series(self):
        day = datetime.date.today().strftime('%B %-d, %Y')
        coming = {'num': 2, 'date': day, 'title': 'Next', 'asin': 'BNEXT', 'img': 'x'}
        self.page_of('ann', {'series': [series(k, coming=coming, **kw) for k, kw in
                   (('U1', {'uf': 1}), ('U2', {'uf': 1}), ('H1', {}), ('A2', {}))]})
        marks.change(self.data, 'ann', {'U2': readers('ann'), 'H1': readers('ben')}, {'alerts': True, 'email': 'm@example.com'})
        out = self.command('mail-releases', '--dry-run')
        self.assertEqual([k for k in ('U1', 'U2', 'H1', 'A2') if f'Series {k}' in out], ['U2', 'A2'])

    def test_no_release_mail_for_a_dropped_series(self):
        day = datetime.date.today().strftime('%B %-d, %Y')
        coming = {'num': 2, 'date': day, 'title': 'Next', 'asin': 'BNEXT', 'img': 'x'}
        self.page_of('ann', {'series': [series('A1', coming=coming), series('A2', coming=coming)]})
        marks.change(self.data, 'ann', {'A1': {'status': 'dropped'}}, {'alerts': True, 'email': 'm@example.com'})
        out = self.command('mail-releases', '--dry-run')
        self.assertIn('Series A2', out); self.assertNotIn('Series A1', out)

    def test_release_mail_for_a_finished_series(self):
        coming = {'num': 2, 'date': datetime.date.today().strftime('%B %-d, %Y'), 'title': 'Next', 'asin': 'BNEXT', 'img': 'x'}
        self.page_of('ann', {'series': [series('A1', coming=coming)]})
        marks.change(self.data, 'ann', {'A1': {'status': 'finished', 'fin': [1, 2]}}, {'alerts': True, 'email': 'm@example.com'})
        out = self.command('mail-releases', '--dry-run')
        self.assertIn('Series A1', out)

    def test_the_weekly_mail_leaves_out_what_its_readers_gave_up(self):
        entry = lambda k: {'title': 'Series ' + k, 'next': 2, 'published': 2}
        keys = ('KEPT', 'DROPPED', 'HIDDEN', 'BENS', 'HALF', 'FINISHED', 'PAUSED')
        self.page_of('ann', {'series': [series(k) for k in keys if k != 'BENS']}); self.page_of('ben', {'series': [series('BENS'), series('HALF')]})
        self.write('changes', {'next_book_out': [entry(k) for k in keys], 'announced': [{'title': 'Series DROPPED', 'book': 3, 'date': 'May 1, 2027'}]})
        self.write('last_sync', {}); self.write('covers', {})
        marks.change(self.data, 'ann', {'DROPPED': readers('ann', status='dropped'), 'HIDDEN': readers('ann', hidden=True), 'KEPT': readers('ann'),
                                                   'HALF': readers('ann', 'ben', status='dropped'), 'FINISHED': readers('ann', status='finished'), 'BENS': readers('ben'), 'PAUSED': readers('ann', status='paused')})
        marks.change(self.data, 'ben', {'BENS': {'status': 'dropped'}})
        out = self.command('mail-changes', '--dry-run')
        self.assertEqual([k for k in keys if f'Series {k}' in out], ['KEPT', 'HALF', 'FINISHED'])

    def test_covers_skip_dropped_series(self):
        self.page_of('ann', {'series': [series('A1'), series('A2')]})
        marks.change(self.data, 'ann', {'A1': {'status': 'dropped'}})
        self.assertEqual(covers.wanted(self.data), ['BA2'])

    def test_single_books_get_a_cover_unfiled_ones_before_the_rest_of_a_series(self):
        many = series('A1'); many['books'].append({'a': 'BA1-2', 'p': 9, 't': 'x', 'd': '2020-01-01'})
        self.page_of('ann', {'series': [many], 'standalone': [{'a': 'FILED', 'by': ['ann']}, {'a': 'NEW', 'uf': 1}, {'a': 'AWAY', 'uf': 1}]})
        marks.change(self.data, 'ann', {'AWAY': {'hidden': True}})
        got = covers.wanted(self.data)
        self.assertNotIn('AWAY', got)
        self.assertLess(got.index('NEW'), got.index('BA1-2'))
        self.assertIn('FILED', got)

    def test_a_single_book_shows_the_cover_of_any_of_its_editions(self):
        self.write('covers', {'162': {'img': 'pic', 'at': '2026-12-21'}})
        got = self.split([], [self.PRINT, self.KINDLE], keep=('covers',))
        self.assertEqual([b.get('cv') for b in got['ann']['standalone']], [{'*': 'pic'}])


if __name__ == '__main__':
    unittest.main()
