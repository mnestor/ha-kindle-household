"""What the Python tests share: a data folder with two readers, and short names for what Amazon and the runs leave behind."""
import io, os, sys, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / 'kindle_household'
sys.path.insert(0, str(APP))
os.environ['PYTHONPATH'] = str(APP)   # for the commands a test starts
from shelves import cli, db, marks, places

DOCUMENTS = {'kindle.json': 'library', 'devices.json': 'devices', 'series.json': 'series', 'series-books.json': 'series_books', 'series-weekly.json': 'series_weekly',
             'genre_reps.json': 'genre_reps', 'shared_series.json': 'shared_series', 'device-names.json': 'device_names', 'recommendations.json': 'recommendations',
             'collections.json': 'collections', 'changes.json': 'changes', 'last-sync.json': 'last_sync', 'last-quick.json': 'last_quick', 'last-return.json': 'last_return'}
TABLES = {'covers.json': 'covers', 'synopses.json': 'synopses', 'genres.json': 'genres', 'preorders.json': 'series_pages', 'book_series.json': 'book_series',
          'hardcover-links.json': 'hardcover_links', 'hardcover-genres.json': 'hardcover_genres', 'releases-notified.json': 'notified'}


class Case(unittest.TestCase):
    PEOPLE = ('Ann', 'Ben')

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name); (self.data / 'marks').mkdir()
        for name in self.PEOPLE: marks.join(self.data, name)
        if len(self.PEOPLE) > 1: marks.give_device(self.data, 'KINDLEOFBEN', 'ben')

    def write(self, name, doc):
        """The whole of it: what was there before is gone."""
        if name in DOCUMENTS: return db.write(self.data, DOCUMENTS[name], doc)
        if name in TABLES:
            with db.connect(self.data) as c: c.execute('DELETE FROM entries WHERE name=?', (TABLES[name],))
            return db.put(self.data, TABLES[name], doc)
        if name.endswith('.min.json'): return db.put(self.data, 'pages', {name.split('.')[0]: doc})
        places.keep(self.data, 'ann', doc['places']); db.put(self.data, 'page_counts', doc['pages']); db.write(self.data, 'places_full', {'ann': doc.get('full', '')})

    def read(self, name):
        if name in DOCUMENTS: return db.read(self.data, DOCUMENTS[name])
        if name in TABLES: return db.table(self.data, TABLES[name])
        return db.table(self.data, 'pages').get(name.split('.')[0])

    def command(self, *args):
        """What it prints."""
        out = io.StringIO()
        with redirect_stdout(out): self.code = cli.main(['--data', str(self.data), *args])
        return out.getvalue()


def readers(*people, **more): return {**{f'by:{p}': True for p in people}, **more}
