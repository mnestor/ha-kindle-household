"""Synopses and recommendations, against a stand-in for Hardcover and for the Amazon pages."""
from unittest import mock
from files import Case, readers
from shelves import amazon, covers, db, enrich, hardcover, marks, synopsis

PAGE = '''<html><title>A Book</title><div id="bookDescription_feature_div" class="celwidget" data-csa-c-asin="">
 <div data-a-expander-name="book_description_expander" class="a-row a-expander-container"><div aria-expanded="false" class="a-expander-content a-expander-partial-collapse-content">
 <p><span class="a-text-bold">A hero falls.</span></p><p>Then &amp; there,<br>she<i> rises</i>.</p> <div>The end.</div> <script>var x = "no";</script></div>
 <div class="a-expander-header"><a><span class="a-expander-prompt">Read more</span></a></div></div></div><div id="other">Something else</div></html>'''


def book(i, title, series=None, pos=None, text=None, similar=(), **kw):
    return {'id': i, 'title': title, 'slug': f'b{i}', 'description': text, 'rating': 4.2, 'compilation': False, 'canonical_id': None,
            'cached_similar_book_ids': list(similar), 'image': {'url': f'https://assets.hardcover.app/{i}.jpg'},
            'contributions': [{'author': {'name': 'An Author'}}], 'default_ebook_edition': {'asin': f'E{i}'},
            'book_series': [{'position': pos, 'series': {'id': series, 'name': f'Series {series}'}}] if series else [], **kw}


class Fake:
    """Answers the three questions the code asks, the way the API documents them."""
    def __init__(self, books, asins): self.books, self.asins, self.calls = {b['id']: b for b in books}, asins, []
    def __call__(self, query, variables):
        self.calls.append(variables)
        if 'editions(' in query: return {'editions': [{'asin': a, 'book': self.books[self.asins[a]]} for a in variables['asins'] if a in self.asins]}
        if 'book_series(' in query:
            return {'book_series': [{'series_id': s['series']['id'], 'book': b} for b in self.books.values() for s in b['book_series']
                                    if s['series']['id'] in variables['ids'] and s['position'] == 1]}
        return {'books': [self.books[i] for i in variables['ids'] if i in self.books]}


def owned(k, asins, **kw):
    return {'k': k, 't': 'Mine ' + k, 'au': 'X', 'n': 3, 'hi': len(asins), 'have': len(asins), 'last': '2026-01-01',
            'books': [{'a': a, 'p': i + 1, 't': a, 'd': '2026-01-01'} for i, a in enumerate(asins)], **kw}


class Synopsis(Case):
    def test_the_description_is_plain_text_in_paragraphs(self):
        self.assertEqual(synopsis.find(PAGE), 'A hero falls.\nThen & there,\nshe rises.\nThe end.')
        self.assertIsNone(synopsis.find('<html><title>x</title></html>'))

    def test_hardcover_text_loses_its_markup(self):
        self.assertEqual(synopsis.clean('<p>One</p><p>Two &amp; three</p>'), 'One\nTwo & three')
        self.assertEqual(synopsis.clean('A plain one with 3 < 4.'), 'A plain one with 3 < 4.')

    def test_a_long_one_is_cut_between_words(self):
        short = synopsis.shorten('word ' * 400)
        self.assertLessEqual(len(short), synopsis.SHOWN + 1); self.assertTrue(short.endswith('word…'))

    def test_a_series_shows_its_first_book_even_when_that_one_is_not_owned(self):
        s = owned('S', ['B2']); s['books'][0]['p'] = 2; s['it'] = {'1': ['B1', 'First'], '3': ['B3', 'Third']}
        self.assertEqual(synopsis.candidates(s), ['B1', 'B2'])
        self.assertEqual(synopsis.pick({'B1': {'text': None}, 'B2': {'text': 'two'}}, synopsis.candidates(s)), 'two')

    def amazon(self, pages, todo, limit=10):
        asked = []
        class Session:
            def get(_, path): asked.append(path.rsplit('/', 1)[1]); return path, pages[asked[-1]]
            def save(_): pass
        with mock.patch.object(amazon, 'Session', lambda file: Session()), mock.patch.object(covers.time, 'sleep'):
            synopsis.from_amazon(self.data, todo, limit, log=lambda *a, **k: None)
        return asked

    def test_amazon_fills_only_what_is_missing(self):
        self.write('synopses.json', {'B1': {'text': 'have it', 'at': '2026-12-22'}})
        self.assertEqual(self.amazon({'B2': PAGE}, [['B1', 'B9'], ['B2']]), ['B2'])
        self.assertTrue(self.read('synopses.json')['B2']['text'].startswith('A hero'))

    def test_five_misses_stop_and_leave_a_note(self):
        self.amazon({f'B{i}': '<title>x</title>' for i in range(9)}, [[f'B{i}'] for i in range(9)])
        self.assertTrue((self.data / synopsis.BROKEN).exists())
        self.assertEqual(self.read('synopses.json'), {})


class Genres(Case):
    def test_the_genres_readers_voted_for_are_kept(self):
        tags = {'Genre': [{'tag': 'Fantasy', 'count': 12}, {'tag': 'LitRPG', 'count': 5}], 'Mood': [{'tag': 'dark', 'count': 30}]}
        self.write('series.json', {'series': [], 'standalone': [{'a': 'B1', 't': 'One', 'd': ''}, {'a': 'B2', 't': 'Two', 'd': ''}, {'a': 'B3', 't': 'Three', 'd': ''}]})
        said, fake = [], Fake([book(1, 'One', cached_tags=tags), book(2, 'Two', cached_tags={}), book(3, 'Three', cached_tags=None)], {'B1': 1, 'B2': 2, 'B3': 3})
        with mock.patch.object(hardcover, 'ask', fake): enrich.from_hardcover(self.data, log=lambda *a: said.append(' '.join(map(str, a))))
        self.assertEqual(self.read('hardcover-genres.json'), {'B1': [['Fantasy', 12], ['LitRPG', 5]]})
        self.assertIn('hardcover: a genre for 1 of 3 single books', said)

    def test_where_the_two_disagree_is_only_said(self):
        self.write('series.json', {'series': [owned('S', ['B1'])], 'standalone': []})
        self.write('genres.json', {'B1': {'r': ['Space Opera'], 'c': []}}); self.write('genre_reps.json', [['S', 'B1']])
        said, fake = [], Fake([book(1, 'One', cached_tags={'Genre': [{'tag': 'Romance', 'count': 3}]})], {'B1': 1})
        with mock.patch.object(hardcover, 'ask', fake): enrich.from_hardcover(self.data, log=lambda *a: said.append(' '.join(map(str, a))))
        self.assertIn('hardcover: another genre than Amazon for 1 of 1 series: Mine S (Space Opera, Hardcover: Romance)', said)


class Recommend(Case):
    def setUp(self):
        super().setUp()
        self.write('series.json', {'series': [owned('S1', ['A1', 'A2']), owned('S2', ['A3']), owned('S3', ['A4'])],
                                   'standalone': [{'a': 'A5', 't': 'Alone', 'd': '2026-01-01'}]})
        marks.change(self.data, 'ann', {'S1': readers('ann'), 'S2': readers('ann', 'ben'), 'S3': readers('ben')})
        self.books = [book(1, 'One', 10, 1, 'Text one', [100, 2, 101, 103, 104]), book(2, 'Two', 20, 1, 'Text two', [101, 102]), book(3, 'Three', 30, 1, None, [102]),
                      book(5, 'Alone', None, None, 'Text alone'),
                      book(100, 'More of one', 10, 3), book(101, 'New later', 40, 2), book(102, 'New single', None, None, '<p>Nice</p>'),
                      book(103, 'Box', None, None, None, compilation=True), book(104, 'Dismissed'), book(401, 'New first', 40, 1, 'First!')]
        self.asins = {'A1': 1, 'A3': 2, 'A4': 3, 'A5': 5}

    def run_it(self, fake=None):
        self.fake = fake or Fake(self.books, self.asins)
        with mock.patch.object(hardcover, 'ask', self.fake): enrich.from_hardcover(self.data, log=lambda *a, **k: None)

    def test_synopses_are_saved_under_the_book_that_matched(self):
        self.run_it()
        self.assertEqual({a: v['text'] for a, v in self.read('synopses.json').items()}, {'A1': 'Text one', 'A3': 'Text two', 'A5': 'Text alone'})

    def test_new_series_start_at_book_one_and_nothing_known_is_suggested(self):
        marks.change(self.data, 'ann', {'hc-104': {'hidden': True}})
        self.run_it()
        recs = self.read('recommendations.json')
        self.assertEqual([r['t'] for r in recs['ann']], ['New first', 'New single'])
        first = recs['ann'][0]
        self.assertEqual((first['k'], first['s'], first['why'], first['sy'], first['a']), ('hc-401', 'Series 40', ['Mine S2', 'Mine S1'], 'First!', 'E401'))

    def test_a_dismissed_suggestion_is_kept_to_bring_it_back(self):
        self.run_it(); marks.change(self.data, 'ann', {'hc-401': {'hidden': True}})
        for _ in range(2): self.run_it()   # every week again
        recs = self.read('recommendations.json')
        self.assertEqual([r['t'] for r in recs['ann']], ['New single', 'Dismissed', 'New first'])   # after the others, and once
        self.assertIn('New first', {r['t'] for r in recs['ben']})

    def test_each_reader_gets_their_own(self):
        self.run_it()
        self.assertEqual({r['t'] for r in self.read('recommendations.json')['ben']}, {'New first', 'New single'})
        self.assertEqual(self.read('recommendations.json')['ben'][0]['why'], ['Mine S3', 'Mine S2'])   # S3 lists it first

    def test_only_the_authors_are_named(self):
        who = lambda name, role: {'author': {'name': name}, 'contribution': role}
        self.books[-1]['contributions'] = [who('Reader', 'Narrator'), who('A', 'Author'), who('B', None), who('Painter', 'Cover Artist')]
        self.run_it()
        self.assertEqual(self.read('recommendations.json')['ann'][0]['au'], 'A, B')
        self.assertIn('contribution ', hardcover.BOOK)

    def test_a_dropped_series_counts_against_its_likes(self):
        marks.change(self.data, 'ann', {'S2': {'status': 'dropped'}})
        self.run_it()
        self.assertNotIn('New single', [r['t'] for r in self.read('recommendations.json')['ann']])

    def test_a_hidden_series_or_book_says_nothing_about_taste(self):
        marks.change(self.data, 'ann', {'S1': {'hidden': True}, 'S2': {'hidden': True}})
        self.run_it()
        self.assertEqual(self.read('recommendations.json')['ann'], [])
        marks.change(self.data, 'ann', {'S1': {'hidden': None}, 'S2': {'hidden': None, 'status': 'finished'}})
        self.run_it()
        self.assertEqual(self.read('recommendations.json')['ann'][0]['why'], ['Mine S2', 'Mine S1'])   # finished is liked

    def test_a_single_book_counts_by_its_status(self):
        self.books[3]['cached_similar_book_ids'] = [102]
        first = lambda: next((r for r in self.read('recommendations.json')['ann'] if r['t'] == 'New single'), {'why': []})
        for status, liked in (('finished', True), ('dropped', False)):
            marks.change(self.data, 'ann', {'A5': readers('ann', status=status)})
            self.run_it()
            self.assertEqual('Alone' in first()['why'], liked, status)

    def test_a_dropped_series_still_counts_against_when_hidden_too(self):
        marks.change(self.data, 'ann', {'S2': {'status': 'dropped', 'hidden': True}})
        self.run_it()
        self.assertNotIn('New single', [r['t'] for r in self.read('recommendations.json')['ann']])

    def test_questions_are_asked_in_batches(self):
        many = [owned(f'M{i}', [f'X{i}']) for i in range(120)]
        self.write('series.json', {'series': many, 'standalone': []})
        self.run_it()
        self.assertTrue(all(len(v.get('asins', [])) <= 50 for v in self.fake.calls))


class ByTitle(Case):
    HITS = [{'title': 'Her Name Is Murder', 'author_names': ['A.C. Merkel'], 'slug': 'her-name', 'description': 'About it'},
            {'title': 'Emma Frost Mystery Series: Vol 4-6', 'author_names': ['Willow Rose'], 'slug': 'vol-4-6'}]

    def setUp(self):
        super().setUp(); self.asked = []

    def ask(self, query, variables):
        if 'editions(' in query: return {'editions': [{'asin': 'D3', 'book': book(3, 'Known')}] if 'D3' in variables['asins'] else []}
        self.asked.append(variables['q'])
        return {'search': {'results': {'hits': [{'document': d} for d in self.HITS]}}}

    def test_title_and_author_have_to_match_and_the_volumes_too(self):
        with mock.patch.object(hardcover, 'ask', self.ask):
            find = lambda t, au: (hardcover.by_title(t, au) or {}).get('slug')
            self.assertEqual(find('Her Name Is Murder: A Time-Stopping Mystery', 'A.C. Merkel'), 'her-name')
            self.assertIsNone(find('Her Name Is Murder', 'Someone Else'))
            self.assertIsNone(find('Her Name Is Murder', ''))
            self.assertIsNone(find('Emma Frost Mystery Series: Vol 1-5', 'Willow Rose'))
            self.assertEqual(find('Emma Frost Mystery Series: Vol 4-6', 'Willow Rose; X'), 'vol-4-6')

    def test_dead_books_get_a_link_and_a_synopsis_once(self):
        one = lambda a, t, au: {'a': a, 't': t, 'au': au, 'd': '2026-01-01'}
        self.write('series.json', {'series': [], 'standalone': [one('D1', 'Her Name Is Murder', 'A.C. Merkel'), one('D2', 'Nowhere', 'Nobody'),
                                                               one('D3', 'Known', 'An Author'), one('OK', 'Fine', 'An Author')]})
        self.write('synopses.json', {'D1': {'text': None, 'at': '2026-12-21', 'gone': True}, 'OK': {'text': 'fine', 'at': '2026-12-21'}})
        self.write('covers.json', {a: {'img': None, 'at': '2026-12-21', 'gone': True} for a in ('D2', 'D3')})
        for _ in range(2):
            with mock.patch.object(hardcover, 'ask', self.ask): enrich.dead_links(self.data, log=lambda *a, **k: None)
        self.assertEqual({a: v['slug'] for a, v in self.read('hardcover-links.json').items()}, {'D1': 'her-name', 'D2': None, 'D3': 'b3'})
        self.assertEqual(self.read('synopses.json')['D1']['text'], 'About it')
        self.assertTrue(self.read('synopses.json')['D1']['gone'])
        self.assertEqual(len(self.asked), 2)


class Main(Case):
    def run_main(self, ask, token=True):
        if token: (self.data / 'options.json').write_text('{"hardcover_token": "x"}')
        self.write('series.json', {'series': [owned('S1', ['A1'])], 'standalone': []})
        with mock.patch.object(hardcover, 'ask', ask), mock.patch.object(synopsis, 'from_amazon') as amazon, mock.patch('builtins.print'):
            enrich.run(self.data)
        return amazon

    def test_the_token_comes_from_the_app_configuration(self):
        for kept, given in ((None, False), ('{}', False), ('{"hardcover_token": null}', False), ('{"hardcover_token": " "}', False), ('{"hardcover_token": "Bearer tok "}', True)):
            if kept: (self.data / 'options.json').write_text(kept)
            self.assertEqual(hardcover.sign_in(self.data), given, kept)
        self.assertEqual(hardcover._token, 'tok')

    def test_without_a_token_only_amazon_is_used(self):
        ask = mock.Mock(); amazon = self.run_main(ask, token=False)
        ask.assert_not_called(); amazon.assert_called_once()
        self.assertFalse((self.data / hardcover.BROKEN).exists())
        self.assertIsNone(db.read(self.data, 'hardcover'))

    def test_a_refused_token_leaves_a_note_without_the_token_and_amazon_still_runs(self):
        amazon = self.run_main(mock.Mock(side_effect=hardcover.Refused('401 invalid_token')))
        amazon.assert_called_once()
        self.assertIn('401', (self.data / hardcover.BROKEN).read_text()); self.assertIsNone(db.read(self.data, 'hardcover'))

    def test_the_note_goes_once_it_works_again(self):
        (self.data / hardcover.BROKEN).write_text('old')
        self.run_main(Fake([book(1, 'One')], {'A1': 1}))
        self.assertFalse((self.data / hardcover.BROKEN).exists())
        self.assertTrue(db.read(self.data, 'hardcover')['at'])   # Settings says when it last worked
