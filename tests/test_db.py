"""The one database: what goes in comes out, and two programs do not undo each other's work."""
import os, sqlite3, threading, unittest
from files import Case
from shelves import db, marks


class Store(Case):
    def test_a_document_is_replaced_and_a_table_grows(self):
        self.assertIsNone(db.read(self.data, 'series')); self.assertEqual(db.read(self.data, 'series', {}), {})
        db.write(self.data, 'series', {'a': 1}); db.write(self.data, 'series', {'b': '’'}); self.assertEqual(db.read(self.data, 'series'), {'b': '’'})
        db.put(self.data, 'covers', {'B1': {'img': 'x'}}); db.put(self.data, 'covers', {'B2': None}); self.assertEqual(db.table(self.data, 'covers'), {'B1': {'img': 'x'}, 'B2': None})
        self.assertEqual(db.table(self.data, 'synopses'), {})

    def test_an_unknown_name_is_a_mistake(self):
        for work in (lambda: db.read(self.data, 'serie'), lambda: db.table(self.data, 'series'), lambda: db.write(self.data, 'covers', {}), lambda: db.put(self.data, 'nope', {'a': 1})):
            with self.assertRaises(KeyError): work()

    def test_two_programs_filling_a_cache_keep_each_others_finds(self):
        def work(n): [db.put(self.data, 'covers', {f'B{n}-{i}': i}) for i in range(15)]
        ts = [threading.Thread(target=work, args=(n,)) for n in range(4)]; [t.start() for t in ts]; [t.join() for t in ts]
        self.assertEqual(len(db.table(self.data, 'covers')), 60)

    def test_only_its_owner_can_read_it_and_it_is_one_file(self):
        db.write(self.data, 'series', 1)
        self.assertEqual(os.stat(db.path(self.data)).st_mode & 0o077, 0)
        with db.connect(self.data) as c: self.assertEqual(c.execute('PRAGMA journal_mode').fetchone()[0], 'delete')

    def test_a_new_one_has_no_readers_and_no_names(self):
        fresh = self.data / 'new'; (fresh / 'marks').mkdir(parents=True)
        self.assertEqual(marks.people(fresh), [])

    def test_one_from_the_first_version_gets_what_was_added_and_keeps_the_rest(self):
        marks.change(self.data, 'ann', {'A1': {'note': 'x'}})
        with db.connect(self.data) as c: c.execute('DROP TABLE devices'); c.execute('ALTER TABLE people DROP COLUMN user'); c.execute('ALTER TABLE people ADD COLUMN kindle TEXT'); c.execute("UPDATE people SET kindle='K1' WHERE id='ben'"); c.execute('PRAGMA user_version = 1')
        self.assertEqual([(p['name'], p['user']) for p in marks.people(self.data)], [('Ann', None), ('Ben', None)])
        self.assertEqual(marks.state(self.data, 'ann')['overrides'], {'A1': {'note': 'x'}}); self.assertEqual(marks.devices(self.data), {'K1': 'ben'})
        with db.connect(self.data) as c: self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0], db.VERSION)


if __name__ == '__main__': unittest.main()
