"""Does what the shelf pages ask for: new books at once, changed marks once nobody has changed one for a minute,
and a borrowed book given back before anything else.

Started by app.py when the web process writes DIR/marks/books-wanted, kindle-wanted or return-wanted. It looks for newer
ones itself before it stops. The pages read how it goes from marks.kindle.
"""
import json, time
from . import collections_, db, marks

QUIET, LOOK = 60, 2   # seconds
BOOKS = ('sync', 'devices', 'covers', 'places', 'rebuild', 'collections')
EXTRAS = ('devices', 'covers', 'places')
TROUBLE = {'sync': 'Amazon could not be read. Try again later.', 'rebuild': 'The pages could not be made again.',
           'collections': 'The Kindle collections could not be updated.'}
SIGN_IN = 'The Amazon sign-in no longer works, so nothing was fetched. Connect it again in Settings.'

def say(data, now, **news): db.write(data, 'now', {**db.read(data, 'now', {}), 'text': '', **news, 'at': now})
def handled(data): return db.read(data, 'now', {}).get('done', {})

def work(data, what, steps, do, clock):
    """Runs the steps up to the first that fails. What is in EXTRAS is only nice to have."""
    done = {**handled(data), 'marks': marks.asked(data, marks.KINDLE), 'books': marks.asked(data, marks.BOOKS)}
    say(data, clock(), state='running', what=what)
    for step in steps:
        rc = do(step)
        if rc and step not in EXTRAS:
            return say(data, clock(), state='failed', text=SIGN_IN if (step, rc) == ('sync', 3) else step == 'collections' and ' '.join(collections_.trouble(data)) or TROUBLE[step], done=done)
    return done

def give_back(data, do, clock):
    wanted = marks.asked(data, marks.RETURN); asin = json.loads(wanted)['asin']
    say(data, clock(), state='running', what='return')
    db.write(data, 'last_return', None)   # or one that broke would be told with the outcome of the one before
    rc = do('return')
    back = db.read(data, 'last_return') or {'asin': asin, 'ok': False, 'ask': False, 'text': 'It went wrong. Look at Amazon whether the book is still borrowed.'}
    if not rc: do('rebuild')
    say(data, clock(), state='done' if back['ok'] else 'failed', text=back['text'], back=back, done={**handled(data), 'return': wanted})

def run(data, do, sleep=time.sleep, clock=time.time):
    while True:
        done, books, changed = handled(data), marks.asked(data, marks.BOOKS), marks.asked(data, marks.KINDLE)
        if marks.asked(data, marks.RETURN) != done.get('return', ''): give_back(data, do, clock)
        elif books != done.get('books', ''):
            finished = work(data, 'books', BOOKS, do, clock)
            if finished: say(data, clock(), state='done', done=finished, new=db.read(data, 'last_quick')['new'], books_at=clock())
        elif changed != done.get('marks', ''):
            if clock() - int(changed) / 1e9 < QUIET:
                say(data, clock(), state='waiting', what='marks'); sleep(LOOK); continue
            finished = work(data, 'marks', ('collections',), do, clock)
            if finished: say(data, clock(), state='done', done=finished)
        else: return
