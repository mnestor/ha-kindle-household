"""The pages themselves: the template with its scripts and one reader's data in it."""
import functools, html, re
from pathlib import Path
from . import accounts, db, marks, progress, series, shelf

HERE = Path(__file__).resolve().parent / 'page'
SKELETON = '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body>'

@functools.cache
def template(name='tracker'):
    page = (HERE / f'{name}.template.html').read_text()
    parts = {'__MENU__': 'menu.html', '__PAGE_CSS__': 'tracker.css', '__SETTINGS_CSS__': 'settings.css', **{f"__{s.stem.upper().replace('-', '_')}__": s.name for s in sorted(HERE.glob('*.js'))}}
    for mark, file in parts.items():
        if mark in page: page = page.replace(mark, (HERE / file).read_text())
    return page

def fill(name, title, **data):
    """title: plain text. data: goes into the page as one JSON document."""
    values = {'__TITLE__': html.escape(title), '__DATA__': db.text(data['doc']).replace('</', '<\\/')}
    # In one pass, so a title or a note that looks like one of the marks stays as it is.
    return SKELETON + re.sub('__TITLE__|__DATA__', lambda m: values[m[0]], template(name)) + '</body></html>'

def shelf_page(data, person, viewer):
    """viewer: whose own shelf it would be, or None. None as long as there is no account to read: Settings has what to do first."""
    sync = progress.show(data)   # before the shelf: made in between, it is only fetched once more
    doc = db.table(data, 'pages').get(person)
    if not doc and sync['state'] == 'idle': return None
    doc = doc or {'owner': person, 'total': 0, 'exported': '', 'series': [], 'standalone': [], 'recs': [], 'dead': {}}
    people = marks.people(data); name = next(p['name'] for p in people if p['id'] == person)
    signed, shared = accounts.load(data), accounts.shared(data)
    readers = [{'id': p['id'], 'name': p['name'], 'app': bool(signed.get(p['id'], {}).get('ok')) and not shared} for p in people]
    return fill('tracker', f'{name}’s Series Shelf', doc={**doc, 'owner': person, 'readers': readers, 'viewer': viewer, 'shared': shared, 'hardcover': bool(db.read(data, 'hardcover', {}).get('set')), 'sync': sync, 'lost': [p['id'] for p in people if signed.get(p['id'], {}).get('ok') is False]})

def rebuild(data):
    """The pages again from the last look at Amazon, without asking it."""
    if not db.read(data, 'series'): return
    if db.read(data, 'library'): series.run(data)
    shelf.run(data)
