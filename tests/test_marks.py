"""Marks: per-field saves, and whose a book is as a list of readers."""
import threading, unittest
from files import Case, readers
from shelves import db, marks


class Change(Case):
    def test_two_tabs_do_not_overwrite_each_other(self):
        marks.change(self.data, 'ann', {'A1': {'note': 'one'}})
        marks.change(self.data, 'ann', {'A2': {'note': 'two'}})
        marks.change(self.data, 'ann', {'A1': {'status': 'paused'}})
        self.assertEqual(marks.state(self.data, 'ann')['overrides'],
                         {'A1': {'note': 'one', 'status': 'paused'}, 'A2': {'note': 'two'}})

    def test_status_is_personal_who_reads_it_is_not(self):
        marks.change(self.data, 'ann', {'A1': readers('ben', status='dropped')})
        self.assertEqual(marks.state(self.data, 'ben')['overrides'], {'A1': readers('ben')})

    def test_null_clears(self):
        marks.change(self.data, 'ann', {'A1': readers('ann', note='x')})
        marks.change(self.data, 'ann', {'A1': {'note': None}})
        self.assertEqual(marks.state(self.data, 'ann')['overrides'], {'A1': readers('ann')})

    def test_a_rating_is_one_to_five_whole_stars_and_personal(self):
        marks.change(self.data, 'ann', {'A1': readers('ann', 'ben', stars=4)})
        self.assertEqual(marks.state(self.data, 'ann')['overrides']['A1']['stars'], 4)
        self.assertNotIn('stars', marks.state(self.data, 'ben')['overrides']['A1'])
        for bad in (0, 6, 2.5, True, '3'):
            with self.assertRaises(ValueError): marks.change(self.data, 'ann', {'A1': {'stars': bad}})

    def test_filing_never_takes_somebody_else_off(self):
        # Until December 2026 one value said whose it was, and the last one to file a book took it from the other.
        for first, second in (('ann', 'ben'), ('ben', 'ann')):
            marks.change(self.data, first, {first: readers(first)}); marks.change(self.data, second, {first: readers(second)})
            self.assertEqual(marks.readers(self.data)[first], ['ann', 'ben'])
        marks.change(self.data, 'ben', {'ann': {'by:ben': None}}); self.assertEqual(marks.readers(self.data)['ann'], ['ann'])
        marks.change(self.data, 'ann', {'ann': {'by:ann': None}}); self.assertNotIn('ann', marks.readers(self.data))

    def test_a_third_person_is_one_more_row(self):
        with db.connect(self.data) as c: c.execute("INSERT INTO people (id, name, at) VALUES ('kim', 'Kim', 3)")
        marks.change(self.data, 'kim', {'A1': readers('kim', status='paused')}); marks.change(self.data, 'ann', {'A1': readers('ann')})
        self.assertEqual((marks.readers(self.data)['A1'], marks.state(self.data, 'ann')['overrides']['A1']), (['ann', 'kim'], readers('ann', 'kim')))

    def test_new_pages_are_asked_for_only_when_one_lacks_something(self):
        asked = marks.signal(self.data, marks.REBUILD)
        def asks(**by):
            before = asked.read_text() if asked.exists() else None
            marks.change(self.data, 'ann', {'A1': {f'by:{p}': v for p, v in by.items()}})
            return (asked.read_text() if asked.exists() else None) != before
        # What nobody reads is on every page already, and what somebody no longer reads is hidden by the page itself.
        self.assertEqual([asks(**by) for by in ({'ann': True}, {'ann': True}, {'ben': True}, {'ann': None}, {'ann': True}, {'ann': None, 'ben': None}, {'ann': True, 'ben': True})],
                         [False, False, True, False, True, True, False])

    def test_where_somebody_stopped_is_their_own(self):
        stop = {'b': 3, 'c': '12', 'd': '2026-12-21'}
        marks.change(self.data, 'ann', {'A1': {'stop': stop}, 'A2': {'stop': {**stop, 'b': None}}})
        self.assertEqual(marks.state(self.data, 'ann')['overrides']['A1'], {'stop': stop})
        self.assertNotIn('stop', marks.state(self.data, 'ben')['overrides'].get('A1', {}))

    def test_a_bad_value_changes_nothing(self):
        for bad in ({'status': 'dumb'}, {'by:bob': True}, {'by:ann': False}, {'by:ann': 'yes'}, {'rd': 'all'}, {'nope': 1}, {'hidden': 'yes'}, {'on': []}, {'fin': 5}, {'fin': [5]}, {'fin': [5, '6']},
                    {'stop': 5}, {'stop': {'b': 3, 'c': '12'}}, {'stop': {'b': '3', 'c': '12', 'd': '2026-12-21'}},
                    {'stop': {'b': None, 'c': '', 'd': '2026-12-21'}}, {'stop': {'b': 3, 'c': '12', 'd': 'today'}}):
            with self.assertRaises(ValueError, msg=bad):
                marks.change(self.data, 'ann', {'A1': {'note': 'x'}, 'A2': bad})
        self.assertEqual(marks.state(self.data, 'ann')['overrides'], {})

    def test_many_series_and_writers_at_once(self):
        def work(n):
            marks.change(self.data, 'ann', {f'S{n}-{i}': {'status': 'dropped'} for i in range(100)})
        ts = [threading.Thread(target=work, args=(n,)) for n in range(6)]
        [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(len(marks.state(self.data, 'ann')['overrides']), 600)

    def test_settings_change_one_at_a_time(self):
        marks.change(self.data, 'ann', {}, {'alerts': True})
        marks.change(self.data, 'ann', {}, {'email': 'a@example.com'})
        self.assertEqual(marks.state(self.data, 'ann')['settings'], {'alerts': True, 'email': 'a@example.com'})


class People(Case):
    PEOPLE = ()

    def test_readers_join_with_an_id_made_of_their_name(self):
        self.assertEqual(marks.join(self.data, '  Zoë  van Dam '), 'zoe-van-dam'); self.assertEqual(marks.join(self.data, 'Both'), 'both-2')
        self.assertEqual([(p['id'], p['name']) for p in marks.people(self.data)], [('zoe-van-dam', 'Zoë van Dam'), ('both-2', 'Both')])
        with self.assertRaises(ValueError): marks.join(self.data, 'Kim')   # two is the most

    def test_no_two_of_the_same_name_and_no_empty_one(self):
        marks.join(self.data, 'Ann')
        for name in ('ann', ' ', 'x' * 41):
            with self.assertRaises(ValueError, msg=name): marks.join(self.data, name)
        self.assertEqual(marks.join(self.data, '李'), 'reader')

    def test_only_somebody_without_books_can_be_taken_out(self):
        for name in ('Ann', 'Ben'): marks.join(self.data, name)
        marks.change(self.data, 'ann', {'A1': readers('ann')})
        with self.assertRaises(ValueError): marks.leave(self.data, 'ann')
        marks.leave(self.data, 'ben'); self.assertEqual(marks.ids(self.data), ['ann'])

    def test_a_home_assistant_user_has_one_shelf(self):
        for name in ('Ann', 'Ben'): marks.join(self.data, name)
        marks.give_device(self.data, 'IPAD', 'ben'); marks.give_device(self.data, 'PHONE', 'ben'); marks.give_device(self.data, 'KINDLEOFBEN', 'ann')   # each has one owner, a reader has many
        self.assertEqual(marks.devices(self.data), {'IPAD': 'ben', 'PHONE': 'ben', 'KINDLEOFBEN': 'ann'})
        marks.give_device(self.data, 'PHONE', None); self.assertEqual(sorted(marks.devices(self.data)), ['IPAD', 'KINDLEOFBEN']); self.assertRaises(ValueError, marks.give_device, self.data, 'X', 'nobody')
        marks.set_person(self.data, 'ann', user='u1'); marks.set_person(self.data, 'ben', user='u1')
        self.assertEqual([p['user'] for p in marks.people(self.data)], [None, 'u1'])
        for bad in ({}, {'name': 'x'}, {'user': 5}): self.assertRaises(ValueError, marks.set_person, self.data, 'ann', **bad)


if __name__ == '__main__':
    unittest.main()
