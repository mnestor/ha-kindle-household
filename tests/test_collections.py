"""Books go into the Kindle collection that their reader's marks ask for, and nothing else of the account is touched."""
import json, unittest, urllib.parse
from unittest import mock
from files import Case, readers
from shelves import accounts, amazon as az, collections_ as kc, connect, counts, db, marks, settings, upload


def shelf(series=(), books=()):
    return {'series': [{'k': k, 't': k, 'books': [{'a': a} for a in asins]} for k, asins in series],
            'standalone': [{'a': a, 't': a} for a in books]}


class Amazon:
    """The account as the Content and Devices page shows it: who holds what, and what is in which collection."""
    def __init__(self, held, gone=(), refuse=(), others=None):
        self.state = {a: 'Active' for a in held} | {a: 'Revoked' for a in gone}
        self.box = dict(others or {}); self.names = {i: 'Old ' + i for i in self.box}
        self.refuse, self.sent, self.says_collections, self.down = set(refuse), [], True, False
        self.unseen = set()   # names of collections without a book in them, which no list shows
        self.loses = 0   # how many times a collection swallows what is added to it after it was made
        self.swallowed = {}

    def get(self, path, headers=None): return path, 'var csrfToken = "tok"'

    def held_in(self, asin): return [{'collectionId': i, 'collectionName': self.names[i]} for i, b in self.box.items() if asin in b]

    def post(self, path, body, headers, tries=3):
        form = dict(urllib.parse.parse_qsl(body))
        assert form['csrfToken'] == 'tok' and form['clientId'] == 'MYCD_WebService'
        if 'activity' in form:
            at = json.loads(form['activityInput'])['fetchCriteria']['startIndex']
            items = [{'asin': a, 'title': 'Title ' + a, 'originType': 'Purchase', 'statusFromPlatformSearch': st,
                      **({'collectionList': self.held_in(a)} if self.says_collections else {})} for a, st in self.state.items()]
            return json.dumps({'success': True, 'GetContentOwnershipData': {'items': items[at:at + 100], 'numberOfItems': len(items)}})
        assert path == '/hz/mycd/ajax'
        [(name, args)] = json.loads(form['data'])['param'].items()
        self.sent.append((name, args))
        if self.down: return json.dumps({name: {'success': False, 'error': 'no'}})
        if name == 'CreateCollection':
            assert tries == 1   # asked twice, it would make two
            if args['collectionName'] in self.unseen: return json.dumps({name: {'success': False, 'error': 'DUPLICATE_COLLECTION_NAME'}})
            i = f'id{len(self.box)}'; self.box[i] = set(); self.names[i] = args['collectionName']
            return json.dumps({name: {'success': True, 'newCollectionItem': {'collectionId': i}}})
        asins = {c['asin'] for c in args['contentList']}; [into] = [c['collectionId'] for c in args['collectionList']]
        assert len(args['categoryList']) == len(asins) <= kc.BATCH
        if name == 'AddContentToCollection':
            if self.refuse & asins: return json.dumps({name: {'success': False}})
            self.swallowed[into] = self.swallowed.get(into, 0) + 1
            if self.swallowed[into] > self.loses: self.box[into] = self.box[into] | asins
        else:
            assert name == 'RemoveContentsFromCollection'
            self.box[into] = self.box[into] - asins
        return json.dumps({name: {'success': True}})

    def by_name(self): return {self.names[i]: sorted(b) for i, b in self.box.items()}


class Base(Case):
    def setUp(self):
        super().setUp()
        for name in ('PAUSE', 'CHANGE_PAUSE'): p = mock.patch.object(az, name, 0); p.start(); self.addCleanup(p.stop)

    def shelves(self, ann, ben=None):
        for n, d in (('ann', ann), ('ben', ben or shelf())): self.write(f'{n}.min.json', d)

    def mark(self, who, **changes): marks.change(self.data, who, changes)

    def one_series(self, *asins):
        self.shelves(shelf([('A', asins)])); self.mark('ann', A=readers('ann'))

    def run_it(self, amazon, *args):
        with mock.patch.object(az, 'Session', lambda *_: amazon): self.said = self.command('collections', *args)
        return self.code


class Collections(Base):
    def test_each_reader_gets_one_place_per_book(self):
        both = [('A', ['a1', 'a2']), ('DROP', ['d1']), ('STOP', ['p1']), ('DONE', ['f1']), ('HIDE', ['h1']), ('NEW', ['n1'])]
        self.shelves(shelf(both, ['solo']), shelf(both + [('BENS', ['s1'])], ['solo']))
        self.mark('ann', A=readers('ann', 'ben'), DROP=readers('ann', 'ben', status='dropped'), STOP=readers('ann', status='paused'),
                  DONE=readers('ann', status='finished'), HIDE=readers('ann', hidden=True, status='dropped'), BENS=readers('ben'),
                  solo=readers('ann', status='dropped'))
        self.mark('ben', A={'status': 'paused'}, BENS={'status': 'dropped'}, STOP={'status': 'dropped'})
        self.assertEqual({a: sorted(n) for a, n in kc.places(self.data).items() if n}, {
            'a1': ['Ann', 'Ben paused'], 'a2': ['Ann', 'Ben paused'], 'd1': ['Ann dropped', 'Ben'], 'p1': ['Ann paused'],
            'f1': ['Ann'], 'h1': ['Ann hidden'], 's1': ['Ben dropped'], 'solo': ['Ann dropped']})

    def test_an_ignored_book_is_in_no_collection_and_leaves_the_one_it_was_in(self):
        self.shelves(shelf([('A', ['a1']), ('B', ['b1']), ('NEW', ['n1'])], ['solo']), shelf([('A', ['a1']), ('NEW', ['n1'])], ['solo']))
        self.mark('ann', A={'ignored': True, **readers('ben')}, B={'ignored': True}, solo={'hidden': True})
        self.assertEqual(kc.places(self.data), {'a1': {'Ben'}, 'b1': set(), 'solo': set()})   # n1: nobody said anything, so it is left alone

    def test_a_returned_book_goes_back_into_its_main_collection(self):
        # Amazon takes a returned book out of every collection (seen 2026-12-23).
        self.one_series('a1', 'a2', 'old'); amazon = Amazon(['a1', 'a2'], gone=['old'])
        self.run_it(amazon, '--apply'); self.assertEqual(amazon.by_name(), {'Ann': ['a1', 'a2']})
        amazon.state['a1'] = 'Revoked'; amazon.box['id0'] = {'a2'}   # given back on Amazon's own page
        self.run_it(amazon, '--weekly'); self.assertEqual(amazon.by_name(), {'Ann': ['a1', 'a2']})   # old was never in it
        amazon.box['id0'] = {'a2'}; self.run_it(amazon, '--weekly'); self.assertEqual(amazon.by_name(), {'Ann': ['a1', 'a2']})

    def test_a_returned_book_follows_its_marks(self):
        self.one_series('a1'); amazon = Amazon(['a1']); self.run_it(amazon, '--apply')
        amazon.state['a1'] = 'Revoked'; amazon.box['id0'] = set(); self.mark('ann', A={'status': 'dropped'})
        self.run_it(amazon, '--weekly'); self.assertEqual(amazon.by_name(), {'Ann': [], 'Ann dropped': ['a1']})

    def test_an_owner_taken_from_a_book_counts_for_its_series(self):
        self.shelves(shelf([('A', ['a1', 'a2'])])); self.mark('ann', a2=readers('ann'))
        self.assertEqual(kc.places(self.data), {'a1': {'Ann'}, 'a2': {'Ann'}})

    def test_without_apply_nothing_is_sent_or_kept(self):
        self.one_series('a1')
        amazon = Amazon(['a1'], others={'x': {'a1'}})
        self.assertEqual(self.run_it(amazon), 0)
        self.assertEqual(amazon.sent, []); self.assertIsNone(self.read('collections.json'))
        self.assertIn('Title a1', self.said); self.assertIn('Old x', self.said)

    def test_apply_makes_the_collections_and_leaves_other_ones_alone(self):
        many = [f'a{i}' for i in range(23)]
        self.shelves(shelf([('A', many), ('B', ['b1', 'back'])]))
        self.mark('ann', A=readers('ann'), B=readers('ann', status='dropped'))
        amazon = Amazon(many + ['b1'], gone=['back'], others={'x': {'a1', 'b1'}})
        self.assertEqual(self.run_it(amazon, '--apply'), 0)
        self.assertEqual(amazon.by_name(), {'Old x': ['a1', 'b1'], 'Ann': sorted(many), 'Ann dropped': ['b1', 'back']})
        amazon.sent.clear(); self.run_it(amazon, '--apply')
        self.assertEqual(amazon.sent, [])

    def test_a_changed_mark_moves_the_book(self):
        self.shelves(shelf([('A', ['a1', 'a2'])], ['s'])); self.mark('ann', A=readers('ann'), s=readers('ann'))
        amazon = Amazon(['a1', 'a2', 's']); self.run_it(amazon, '--apply')
        self.mark('ann', s={'status': 'paused'}); self.run_it(amazon, '--apply')
        self.assertEqual(amazon.by_name(), {'Ann': ['a1', 'a2'], 'Ann paused': ['s']})

    def test_a_returned_loan_stays_where_it_is(self):
        self.one_series('a1')
        amazon = Amazon(['a1']); self.run_it(amazon, '--apply'); amazon.sent.clear()
        amazon.state['a1'] = 'Revoked'; self.run_it(amazon, '--apply')
        self.assertEqual(amazon.sent, [])

    def test_the_weekly_run_waits_for_a_full_run_by_hand(self):
        self.one_series('a1', 'a2')
        amazon = Amazon(['a1', 'a2'])
        self.run_it(amazon, '--weekly'); self.assertEqual(amazon.sent, [])
        self.run_it(amazon, '--apply', '--limit', '1'); self.assertEqual(amazon.by_name(), {'Ann': ['a1']})
        self.run_it(amazon, '--weekly'); self.assertEqual(amazon.by_name(), {'Ann': ['a1']})
        self.run_it(amazon, '--apply'); amazon.state['a3'] = 'Active'
        self.one_series('a1', 'a2', 'a3'); self.run_it(amazon, '--weekly')
        self.assertEqual(amazon.by_name(), {'Ann': ['a1', 'a2', 'a3']})

    def test_a_book_amazon_refuses_does_not_hold_up_the_others(self):
        self.one_series('a1', 'a2', 'a3')
        amazon = Amazon(['a1', 'a2', 'a3'], refuse=['a2'])
        self.assertEqual(self.run_it(amazon, '--apply'), 0)
        self.assertEqual(amazon.by_name(), {'Ann': ['a1', 'a3']}); self.assertIn('Title a2', self.said)
        amazon.sent.clear(); self.run_it(amazon, '--apply')
        self.assertEqual(amazon.sent, [])

    def test_one_refused_book_is_no_trouble_and_is_tried_again_after_a_month(self):
        self.one_series('a1')
        amazon = Amazon(['a1', 'a2'], refuse=['a2']); self.run_it(amazon, '--apply')
        self.one_series('a1', 'a2')
        self.assertEqual(self.run_it(amazon, '--apply'), 0); self.assertFalse((self.data / kc.BROKEN).exists())
        amazon.refuse = set(); amazon.sent.clear(); self.run_it(amazon, '--apply'); self.assertEqual(amazon.sent, [])
        doc = self.read('collections.json'); doc['refused'][0][2] = '2026-01-01'; self.write('collections.json', doc)
        self.run_it(amazon, '--apply'); self.assertEqual(amazon.by_name(), {'Ann': ['a1', 'a2']})

    def test_a_book_listed_twice_counts_as_held_when_one_entry_is(self):
        self.shelves(shelf([('A', ['a1'])])); self.mark('ann', A=readers('ann'))
        twice = [{'a': 'a1', 'st': 'Active'}, {'a': 'a1', 'st': 'Revoked'}, {'a': 'a1', 'st': 'Active'}]
        self.assertEqual(kc.compare(twice, kc.places(self.data), {}), [('add', 'Ann', 'a1')])

    def test_it_does_not_make_a_second_collection_of_the_same_name(self):
        self.one_series('a1')
        amazon = Amazon(['a1'], others={'x': {'a1'}}); amazon.names['x'] = 'Ann'
        self.assertEqual(self.run_it(amazon, '--apply'), 1); self.assertEqual(amazon.sent, [])
        self.assertIn('already has a collection called “Ann”', self.said)

    def test_trouble_is_noted_for_the_mail_and_cleared_when_it_works(self):
        self.one_series('a1')
        amazon = Amazon(['a1']); amazon.down = True; note = self.data / kc.BROKEN
        self.assertEqual(self.run_it(amazon, '--apply'), 1); self.assertTrue(note.exists())
        amazon.down = False
        self.assertEqual(self.run_it(amazon, '--apply'), 0); self.assertFalse(note.exists())

    def test_a_collection_made_before_the_trouble_is_not_made_twice(self):
        self.one_series('a1')
        amazon = Amazon(['a1'], refuse=['a1'])
        self.assertEqual(self.run_it(amazon, '--apply'), 1)
        amazon.refuse = set()
        self.assertEqual(self.run_it(amazon, '--apply'), 0)
        self.assertEqual([n for n, _ in amazon.sent].count('CreateCollection'), 1)
        self.assertEqual(amazon.by_name(), {'Ann': ['a1']})

    def test_it_stops_when_amazon_no_longer_says_what_is_in_a_collection(self):
        self.one_series('a1')
        amazon = Amazon(['a1']); amazon.says_collections = False
        self.assertEqual(self.run_it(amazon, '--apply'), 1); self.assertEqual(amazon.sent, [])

    def test_what_nobody_filed_stays_where_it_is(self):
        self.one_series('a1')
        amazon = Amazon(['a1']); self.run_it(amazon, '--apply'); amazon.sent.clear()
        self.mark('ann', A={'by:ann': None}); self.assertEqual(self.run_it(amazon, '--apply'), 0)
        self.shelves(shelf()); self.assertEqual(self.run_it(amazon, '--apply'), 0)
        self.assertEqual(amazon.sent, [])

    def test_it_can_take_over_a_collection_that_was_there(self):
        self.shelves(shelf([('A', ['a1', 'a2']), ('B', ['b1']), ('U', ['u1'])])); self.mark('ann', A=readers('ann'), B=readers('ann', status='paused'))
        amazon = Amazon(['a1', 'a2', 'b1', 'u1'], others={'x': {'a1', 'b1', 'u1'}}); amazon.names['x'] = 'ann'
        self.assertEqual(self.run_it(amazon, '--take-over', 'Ann'), 0)
        self.assertEqual(amazon.sent, []); self.assertIsNone(self.read('collections.json'))
        self.assertEqual(self.run_it(amazon, '--take-over', 'Ann', '--apply'), 0)
        self.assertEqual(amazon.by_name(), {'ann': ['a1', 'a2', 'u1'], 'Ann paused': ['b1']})
        self.assertEqual(self.read('collections.json')['before'], {'Ann': ['a1', 'b1', 'u1']})
        amazon.sent.clear(); self.assertEqual(self.run_it(amazon, '--apply'), 0); self.assertEqual(amazon.sent, [])

    def test_taking_over_needs_exactly_one_collection_of_that_name(self):
        self.one_series('a1')
        amazon = Amazon(['a1', 'a2'], others={'x': {'a1'}, 'y': {'a2'}})
        self.assertEqual(self.run_it(amazon, '--take-over', 'Ann', '--apply'), 1)
        amazon.names = {'x': 'Ann', 'y': 'Ann'}
        self.assertEqual(self.run_it(amazon, '--take-over', 'Ann', '--apply'), 1); self.assertEqual(amazon.sent, [])

    def dropped_and_kept(self, *dropped):
        self.shelves(shelf([('A', ['a1', 'back']), ('D', dropped)]))
        self.mark('ann', A=readers('ann'), D=readers('ann', status='dropped'))

    def test_returned_books_go_everywhere_but_in_the_main_collection(self):
        self.shelves(shelf([('A', ['a1', 'back']), ('D', ['r1', 'r2'])]))
        self.mark('ann', A=readers('ann'), D=readers('ann', status='dropped'))
        amazon = Amazon(['a1'], gone=['back', 'r1', 'r2']); self.run_it(amazon, '--apply')
        self.assertEqual(amazon.by_name(), {'Ann': ['a1'], 'Ann dropped': ['r1', 'r2']})
        amazon.state['back'] = 'Active'; self.run_it(amazon, '--weekly')
        self.assertEqual(amazon.by_name(), {'Ann': ['a1', 'back'], 'Ann dropped': ['r1', 'r2']})

    def test_books_lost_by_a_new_collection_are_added_again(self):
        for args in (['--apply', '--limit', '3'], ['--apply']):
            with self.subTest(args):
                self.write('collections.json', {})
                self.one_series('a1', 'a2', 'a3')
                amazon = Amazon(['a1', 'a2', 'a3']); amazon.loses = 1
                self.assertEqual(self.run_it(amazon, *args), 0)
                self.assertEqual(amazon.by_name(), {'Ann': ['a1', 'a2', 'a3']}); self.assertIn('3 of 3', self.said)
                self.assertEqual([n for n, _ in amazon.sent].count('CreateCollection'), 1)

    def test_when_nothing_ever_arrives_it_says_so_and_the_weekly_run_stays_off(self):
        self.one_series('a1', 'a2')
        amazon = Amazon(['a1', 'a2']); amazon.loses = 99
        self.assertEqual(self.run_it(amazon, '--apply'), 1)
        self.assertIn('0 of 2', self.said); self.assertTrue((self.data / kc.BROKEN).exists())
        self.assertLessEqual(len(amazon.sent), 1 + kc.ROUNDS)
        amazon.sent.clear(); self.run_it(amazon, '--weekly'); self.assertEqual(amazon.sent, [])

    def test_what_is_known_saves_reading_the_account_first(self):
        self.one_series('a1'); amazon = Amazon(['a1', 'a2']); reads = []
        real = amazon.post
        amazon.post = lambda path, body, *a, **k: (reads.append(1) if 'activity=' in body else None, real(path, body, *a, **k))[1]
        self.run_it(amazon, '--weekly', '--known'); self.assertEqual((amazon.sent, reads), ([], []))   # not before the first full run
        self.run_it(amazon, '--apply'); reads.clear()
        self.assertEqual(self.run_it(amazon, '--weekly', '--known'), 0); self.assertEqual(reads, [])
        self.one_series('a1', 'a2'); self.assertEqual(self.run_it(amazon, '--weekly', '--known'), 0)
        self.assertEqual((amazon.by_name(), len(reads)), ({'Ann': ['a1', 'a2']}, 1))
        self.run_it(amazon, '--weekly', '--known'); self.assertEqual(len(reads), 1)



class Everywhere(Base):
    """A second account gets the same collections as the first, of everybody."""
    def setUp(self):
        super().setUp(); (self.data / 'device-ben.json').write_text('{}')
        self.shelves(shelf([('A', ['a1', 'a2']), ('H', ['h1'])]), shelf([('B', ['b1'])])); self.mark('ann', A=readers('ann'), H=readers('ann', hidden=True), B=readers('ben'))
        self.ann, self.ben = Amazon(['a1', 'a2', 'h1', 'b1']), Amazon(['a1', 'h1', 'b1', 'own'], others={'x': {'own'}})
        self.all = {'Ann': ['a1', 'a2'], 'Ann hidden': ['h1'], 'Ben': ['b1']}; self.bens = {'Old x': ['own'], 'Ann': ['a1'], 'Ann hidden': ['h1'], 'Ben': ['b1']}

    def go(self, *args):
        def session(data, file=None): return self.ben if file and file.name == 'device-ben.json' else self.ann
        with mock.patch.object(az, 'Session', session): self.said = self.command('collections', *args)
        return self.code

    def both(self): return self.ann.by_name(), self.ben.by_name()

    def test_all_of_them_with_the_books_that_account_has(self):
        self.assertEqual(self.go('--apply'), 0); self.assertEqual(self.both(), (self.all, self.bens))
        self.ann.sent.clear(); self.ben.sent.clear(); self.go('--weekly'); self.go('--weekly', '--known'); self.assertEqual((self.ann.sent, self.ben.sent), ([], []))
        self.assertEqual({i['a'] for i in db.read(self.data, 'devices')['own']}, {'a1', 'a2', 'h1', 'b1'})   # still the first account's list

    def test_a_changed_mark_moves_the_book_in_both(self):
        self.go('--apply'); self.mark('ann', A={'status': 'paused'}); self.assertEqual(self.go('--weekly', '--known'), 0)
        for box in self.both(): self.assertIn('a1', box['Ann paused']); self.assertNotIn('a1', box['Ann'])

    def test_an_account_connected_later_catches_up_by_itself(self):
        (self.data / 'device-ben.json').unlink(); self.go('--apply'); self.assertEqual(self.both(), (self.all, {'Old x': ['own']}))
        (self.data / 'device-ben.json').write_text('{}'); self.go('--weekly', '--known'); self.assertEqual(self.both(), (self.all, self.bens))

    def test_nothing_is_sent_without_apply_or_when_switched_off(self):
        self.go(); self.go('--weekly'); self.assertEqual((self.ann.sent, self.ben.sent), ([], []))

    def test_trouble_with_one_does_not_stop_the_other(self):
        for bad, good, name in ((self.ann, self.ben, 'Ann'), (self.ben, self.ann, 'Ben')):
            with self.subTest(name):
                self.mark('ann', A={'status': 'paused' if name == 'Ann' else 'dropped'}); bad.down = True; self.assertEqual(self.go('--apply'), 1); self.assertIn(name + ':', (self.data / kc.BROKEN).read_text()); self.assertIn('Ben', good.by_name())
                bad.down = False; self.assertEqual(self.go('--apply'), 0); self.assertFalse((self.data / kc.BROKEN).exists())

    def test_a_lost_sign_in_is_noted_with_its_reader(self):
        accounts.note(self.data, 'ann', True); accounts.note(self.data, 'ben', True)
        def lost(*a, **k): raise az.NotSignedIn('gone')
        self.ben.get = lost; self.assertEqual(self.go('--apply'), 1); self.assertEqual(self.ann.by_name(), self.all)
        self.assertEqual({p: a['ok'] for p, a in accounts.load(self.data).items()}, {'ann': True, 'ben': False})

    def test_the_same_account_twice_gets_one_set(self):
        self.ben = self.ann; self.assertEqual(self.go('--apply'), 0); self.go('--weekly'); self.assertEqual(self.ann.by_name(), self.all); self.assertIn('same account', self.said)

    def test_a_collection_somebody_made_there_is_not_touched(self):
        self.ben.box['y'] = {'own'}; self.ben.names['y'] = 'ann'; self.assertEqual(self.go('--apply'), 1)
        self.assertEqual(self.ben.sent, []); self.assertIn('Ben: ', (self.data / kc.BROKEN).read_text()); self.assertEqual(self.ann.by_name(), self.all)

    def test_a_name_that_is_taken_unseen_holds_up_only_itself(self):
        self.ben.unseen = {'Ben'}; self.assertEqual(self.go('--apply'), 1)
        self.assertEqual(self.ben.by_name(), {n: b for n, b in self.bens.items() if n != 'Ben'})
        self.assertNotIn('not done', self.said)
        [told] = [t for t in settings.show(self.data, {'id': 'u', 'name': 'u', 'admin': True})['trouble']]
        self.assertIn('Ben already has a collection called “Ben”', told); self.assertEqual(counts.state(self.data)['collections_problem'], kc.trouble(self.data))
        self.assertIn('Kindle collections, Ben: add 1 to “Ann”', self.said); self.assertEqual(self.said.count('already has a collection'), 1)   # and once in the log
        self.ben.unseen = set(); self.assertEqual(self.go('--weekly'), 0); self.assertEqual(self.ben.by_name(), self.bens)
        self.assertEqual((settings.show(self.data, {'id': 'u', 'name': 'u', 'admin': True})['trouble'], counts.state(self.data)['collections_problem']), ([], []))

    def test_every_trouble_says_whose_account_and_what_to_do(self):
        self.ben.down = True; self.go('--apply'); [told] = kc.trouble(self.data); self.assertIn('Ben', told); self.assertIn('log', told); self.assertNotIn('Refused', told)
        self.ben.get = mock.Mock(side_effect=az.NotSignedIn('x')); self.go('--apply'); self.assertRegex(kc.trouble(self.data)[0], 'Ben.*Settings')
        db.write(self.data, 'options', {'collections': False}); self.assertEqual(kc.trouble(self.data), [])   # nobody waits for them

    def test_an_account_without_any_collection_or_book(self):
        real = self.ben.held_in; self.ben.box.clear(); post = self.ben.post
        def silent(path, body, *a, **k):   # leaves the collections out while there are none
            self.ben.says_collections = bool(self.ben.box); return post(path, body, *a, **k)
        self.ben.post = silent; self.assertEqual(self.go('--apply'), 0); self.assertEqual(self.ben.by_name(), {n: b for n, b in self.bens.items() if n != 'Old x'})
        self.ben = Amazon([]); db.put(self.data, 'their_collections', {'ben': None}); self.assertEqual(self.go('--apply'), 0); self.assertEqual(self.ben.sent, [])

    def keep(self, person, name):
        connect.order(self.data, person, 'start'); job = connect.Job(self.data, json.loads(marks.asked(self.data, marks.CONNECT))); job.device = 'd'; job.keep({}, name)

    def test_connecting_asks_for_them_and_another_account_starts_anew(self):
        self.keep('ben', 'Ben B'); self.assertTrue(marks.asked(self.data, marks.KINDLE)); self.go('--apply')
        self.keep('ben', 'Ben B'); self.go('--weekly'); self.assertEqual(self.ben.by_name(), self.bens)
        self.keep('ben', 'Kim K'); self.ben = Amazon(['a1']); self.assertEqual(self.go('--weekly'), 0); self.assertEqual(self.ben.by_name(), {'Ann': ['a1']})

    def test_they_stay_known_when_a_database_is_brought_in(self):
        self.go('--apply'); body = db.path(self.data).read_bytes()
        with db.connect(self.data) as c: c.execute("DELETE FROM entries WHERE name='their_collections'")
        without = db.path(self.data).read_bytes(); db.path(self.data).write_bytes(body); upload.take(self.data, without); upload.swap(self.data)
        self.ben.sent.clear(); self.assertEqual(self.go('--weekly'), 0); self.assertEqual(self.ben.sent, [])


if __name__ == '__main__':
    unittest.main()
