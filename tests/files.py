"""What the Python tests share: a data folder with two readers, and short names for what Amazon and the runs leave behind."""
import io, os, sys, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / 'kindle_household'
sys.path.insert(0, str(APP))
os.environ['PYTHONPATH'] = str(APP)   # for the commands a test starts
from shelves import cli, db, marks


class Case(unittest.TestCase):
    PEOPLE = ('Ann', 'Ben')

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name); (self.data / 'marks').mkdir()
        for name in self.PEOPLE: marks.join(self.data, name)
        if len(self.PEOPLE) > 1: marks.give_device(self.data, 'KINDLEOFBEN', 'ben')

    def write(self, name, doc):
        """The whole of it, by its name in the database: what was there before is gone."""
        if name in db.DOCUMENTS: return db.write(self.data, name, doc)
        with db.connect(self.data) as c: c.execute('DELETE FROM entries WHERE name=?', (name,))
        db.put(self.data, name, doc)

    def read(self, name): return db.read(self.data, name) if name in db.DOCUMENTS else db.table(self.data, name)

    def page_of(self, person, doc=None):
        """What a reader's page is made from; with doc, that from now on."""
        if doc is not None: db.put(self.data, 'pages', {person: doc})
        return db.table(self.data, 'pages').get(person)

    def command(self, *args):
        """What it prints."""
        out = io.StringIO()
        with redirect_stdout(out): self.code = cli.main(['--data', str(self.data), *args])
        return out.getvalue()


def readers(*people, **more): return {**{f'by:{p}': True for p in people}, **more}
