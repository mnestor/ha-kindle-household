"""python3 -m shelves <command>: everything the shelves do. app.py starts the others from here."""
import argparse, os, subprocess, sys, time
from pathlib import Path

DATA = Path(os.environ.get('SHELVES_DATA') or '/data')

def session(data):
    from . import amazon
    return amazon.Session(data)

def steps(a):
    """Runs one command in its own process, so one that breaks does not take the others along. Returns its exit code."""
    base = [sys.executable, '-m', 'shelves', '--data', str(a.data)]
    return lambda *args: subprocess.run([*base, *args]).returncode

def weekly(a):
    from . import accounts, db, marks, progress
    step, main = steps(a), marks.ids(a.data)[0]
    progress.start(a.data)
    rc = step('sync')
    if not rc:   # covers after the sync, so this week's new books get theirs this week
        progress.at(a.data, 'extras')
        for args in (['devices'], ['covers', '--limit', '150'], ['rebuild']): step(*args)
        progress.drew(a.data)
        for args in (['enrich'], ['rebuild']): step(*args)
        progress.done(a.data)
        step('collections', '--weekly')   # reads the pages
        accounts.note(a.data, main, True)
    else: progress.failed(a.data, 'signin' if rc == 3 else 'broken')
    if rc == 3: accounts.note(a.data, main, False, db.read(a.data, 'last_sync', {}).get('error', ''))
    step('mail-changes', '--rc', str(rc))
    return rc

def now(a):
    from . import now as runner
    commands = {'return': ['return'], 'sync': ['sync', '--quick'], 'devices': ['devices'], 'covers': ['covers', '--limit', '12'], 'places': ['places'], 'rebuild': ['rebuild'], 'collections': ['collections', '--weekly', '--known']}
    step = steps(a); runner.run(a.data, lambda name: step(*commands[name]))

def rebuild(a, settle=3):
    from . import marks, pages, places
    places.drop_unused(a.data)
    while True:
        if a.asked: time.sleep(settle)   # several books are often filed in a row
        asked = marks.asked(a.data, marks.REBUILD)
        pages.rebuild(a.data)
        if not a.asked or marks.asked(a.data, marks.REBUILD) == asked: return

def sync(a):
    from . import amazon, sync as work
    if not a.check: return work.run(a.data, quick=a.quick)
    try: amazon.log('session ok —', amazon.check(session(a.data)), 'titles')
    except amazon.NotSignedIn as e: amazon.log('NOT SIGNED IN —', str(e)[:200]); return 3

def devices(a):
    from . import devices as work
    work.update(a.data)
    work.file(a.data)

def covers(a):
    from . import covers as work
    work.fill(a.data, a.limit)

def enrich(a):
    from . import enrich as work
    work.run(a.data, a.limit, ask_amazon=not a.no_amazon)

def places(a):
    from . import amazon, places as work
    if not work.apps(a.data): return print('places: no Amazon account connected')
    s = session(a.data)
    return work.update(a.data, lambda file: amazon.Kindle(file, s), a.all, log=amazon.log)

def collections(a):
    from . import collections_
    return collections_.update(a.data, apply_all=a.apply, limit=a.limit, weekly=a.weekly, known=a.known, take=a.take_over)

def give_back(a):
    from . import amazon, returns
    s = session(a.data)
    return returns.run(a.data, s, lambda file, asin: amazon.Kindle(file, s).place(asin), amazon.log)

def keepalive(a):
    from . import keepalive as work
    return work.run(a.data, a.dry_run)

def mail_changes(a):
    from . import mail_changes as work
    work.run(a.data, a.rc, a.dry_run)

def mail_releases(a):
    from . import mail_releases as work
    work.run(a.data, a.dry_run, a.preview)

def connect(a):
    from . import connect as work
    work.run(a.data)

def swap(a):
    from . import upload
    upload.swap(a.data)

def device_name(a):
    from . import db
    db.write(a.data, 'device_names', {**db.read(a.data, 'device_names', {}), a.id: a.name})

def show(a):
    import json
    from . import db
    print(json.dumps(db.read(a.data, a.what) if a.what in db.DOCUMENTS else db.table(a.data, a.what), indent=1, ensure_ascii=False))

def serve(a):
    from . import web
    web.serve(a.data)

def app(a):
    from . import app as work
    work.run(a.data)

COMMANDS = {
    'weekly': (weekly, 'everything that happens once a week', {}),
    'now': (now, 'what the pages asked for: a return, new books, changed collections', {}),
    'keepalive': (keepalive, 'the daily look at the sign-in and the reading places', {'--dry-run': {}}),
    'rebuild': (rebuild, 'the pages again, without asking Amazon', {'--asked': {'help': 'and again while the pages ask for it'}}),
    'sync': (sync, 'the library from Amazon', {'--quick': {'help': 'only what new books need'}, '--check': {'help': 'only whether the sign-in works: 0 or 3'}}),
    'devices': (devices, 'whose the devices are, and the books on them', {}),
    'covers': (covers, 'covers the series pages do not have', {'--limit': {'type': int, 'default': 150}}),
    'enrich': (enrich, 'synopses and recommendations', {'--limit': {'type': int, 'default': 200, 'help': "of Amazon's pages"}, '--no-amazon': {}}),
    'places': (places, 'where everybody is in their books', {'--all': {'help': 'also the books that are not on loan'}}),
    'collections': (collections, 'the Kindle collections; without --apply it only says what it would do', {
        '--apply': {}, '--limit': {'type': int, 'help': 'at most this many books'}, '--weekly': {'help': 'make the changes if a full run by hand came before'},
        '--known': {'help': 'go by the last look at the account'}, '--take-over': {'action': 'append', 'default': [], 'metavar': 'NAME', 'help': 'use the collection of that name'}}),
    'return': (give_back, 'give back the book a page asked for', {}),
    'mail-changes': (mail_changes, 'the weekly mail', {'--rc': {'type': int, 'default': 0, 'help': 'how the sync ended'}, '--dry-run': {}}),
    'mail-releases': (mail_releases, 'the release-day mail', {'--dry-run': {}, '--preview': {'help': 'the next three as a sample'}}),
    'device-name': (device_name, 'names a device, as "Ann\'s phone"', {'id': {}, 'name': {}}),
    'show': (show, 'prints one thing the database holds, such as last_sync', {'what': {}}),
    'connect': (connect, 'connect the Amazon account a page asked for', {}),
    'swap': (swap, 'put the uploaded database in the place of this one', {}),
    'serve': (serve, 'the pages', {}),
    'app': (app, 'everything: the pages, and the jobs when they are due', {}),
}

def main(argv=None):
    ap = argparse.ArgumentParser(prog='shelves', description=__doc__)
    ap.add_argument('--data', type=Path, default=DATA)
    sub = ap.add_subparsers(dest='command', required=True)
    for name, (work, about, options) in COMMANDS.items():
        p = sub.add_parser(name, help=about, description=about); p.set_defaults(work=work)
        for flag, how in options.items(): p.add_argument(flag, **({'action': 'store_true', **how} if flag.startswith('--') and not {'type', 'action'} & set(how) else how))
    a = ap.parse_args(argv)
    return a.work(a) or 0
