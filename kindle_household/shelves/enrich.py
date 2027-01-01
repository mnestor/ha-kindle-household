"""Synopses, recommendations and missing genres, looked up once a week after the sync.

Hardcover is asked about every series and single book by ASIN: that gives the synopses it has and, from the books
similar to what each reader keeps, the recommendations. It also knows which series an omnibus is about. Amazon's own book pages then fill in the synopses still
missing, unfiled books first. Books Amazon has dropped or says nothing about are looked up at Hardcover by title and
author.
"""
import datetime, re
from . import covers, db, hardcover, marks, physical, sets, shelf, sync, synopsis

SHORTLIST = 150   # similar books looked up per reader; many turn out to be known, or the same series
SHOWN = 30        # recommendations per reader
RANK_FLAT = 10    # softens the lead of rank 1, so being similar to several series counts for more

def library(data):
    d = db.read(data, 'series', {})
    return d.get('series', []), d.get('standalone', [])

def _series_of(book):
    rows = [r for r in book.get('book_series') or [] if r.get('series')]
    return next((r for r in rows if r.get('featured')), rows[0] if rows else None)

def _authors(book):
    """Hardcover lists narrators, translators and cover artists along with them; no role means author."""
    names = [c['author']['name'] for c in book.get('contributions') or [] if c.get('author') and (c.get('contribution') or 'Author') == 'Author']
    return ', '.join(names[:3])

def _likes(ov, readers, reader, key, books=()):
    """1 for what the reader keeps or finished, -1 for what they dropped, 0 for what they hid and for the rest."""
    if not any(reader in readers.get(k, ()) for k in ([key] if key in readers else [b['a'] for b in books])): return 0
    mark = ov.get(key) or {}
    return -1 if mark.get('status') == 'dropped' else 0 if mark.get('hidden') else 1

def recommend(series, standalone, found, known_books, state, readers, reader):
    ov = state['overrides']
    sources = [(s['t'], _likes(ov, readers, reader, s['k'], s['books']), synopsis.candidates(s)) for s in series]
    sources += [(b['t'], _likes(ov, readers, reader, b['a']), [b['a']]) for b in standalone]
    votes = {}   # book id -> {title of the source: score}
    for title, likes, asins in sources:
        book = next((found[a] for a in asins if a in found), None)
        if not likes or not book: continue
        for rank, i in enumerate(book.get('cached_similar_book_ids') or []):
            votes.setdefault(i, {})[title] = likes / (RANK_FLAT + rank)

    known_series = {r['series']['id'] for b in known_books for r in b.get('book_series') or [] if r.get('series')}
    known_ids = {b['id'] for b in known_books}
    names = {hardcover.name(s['t']) for s in series} | {hardcover.name(b['t']) for s in series for b in s['books']} | {hardcover.name(b['t']) for b in standalone}
    ids = sorted((i for i in votes if i not in known_ids), key=lambda i: -sum(votes[i].values()))[:SHORTLIST]
    books = hardcover.by_id(i for i in ids if sum(votes[i].values()) > 0)

    later = {row['series']['id'] for b in books.values() if (row := _series_of(b)) and row.get('position') != 1}
    first = hardcover.first_books(later - known_series)
    picks = {}   # book id -> [book, votes]; a later book counts for book 1 of its series
    for i, b in books.items():
        row = _series_of(b)
        if row and row['series']['id'] in known_series: continue
        target = first.get(row['series']['id'], b) if row else b
        pick = picks.setdefault(target['id'], [target, {}])[1]
        for title, score in votes[i].items(): pick[title] = max(pick.get(title, score), score, key=abs)

    out = []
    for b, score in sorted(picks.values(), key=lambda p: -sum(p[1].values())):
        row, key = _series_of(b), f"hc-{b['id']}"
        if b.get('compilation') or b.get('canonical_id') or (ov.get(key) or {}).get('hidden'): continue
        if hardcover.name(b['title']) in names or (row and hardcover.name(row['series']['name']) in names) or sum(score.values()) <= 0: continue
        why = [t for t, s in sorted(score.items(), key=lambda x: -x[1]) if s > 0][:3]
        image = (b.get('image') or {}).get('url') or ''
        out.append({'k': key, 't': b['title'], 'au': _authors(b),
                    's': row['series']['name'] if row else None, 'why': why, 'sy': synopsis.shorten(synopsis.clean(b.get('description'))),
                    'a': (b.get('default_ebook_edition') or {}).get('asin'), 'r': b.get('rating'), 'sl': b.get('slug'),
                    'img': image if image.startswith('https://assets.hardcover.app/') else None})
    return out[:SHOWN]

def keep_genres(data, series, standalone, found, log):
    db.put(data, 'hardcover_genres', {a: tags for a, book in found.items() if (tags := hardcover.genres(book))})
    tags, amazon, reps = db.table(data, 'hardcover_genres'), db.table(data, 'genres'), dict(db.read(data, 'genre_reps', []))
    log(f"hardcover: a genre for {sum(bool(shelf.voted_genre(tags, [b['a']])[0]) for b in standalone)} of {len(standalone)} single books")
    pairs = [(s['t'], shelf.genre_for(amazon.get(reps.get(s['k'])))[0], shelf.voted_genre(tags, synopsis.candidates(s))[0]) for s in series]
    log(f'hardcover: a genre for {sum(bool(b) for _, a, b in pairs if not a)} of {sum(not a for _, a, _ in pairs)} series without one')
    # Amazon's stays; this is to judge from whether it should.
    other = [f'{t} ({a}, Hardcover: {b})' for t, a, b in pairs if a and b and a != b]
    if other: log(f"hardcover: another genre than Amazon for {len(other)} of {sum(bool(a and b) for _, a, b in pairs)} series: {'; '.join(other[:40])}")

def from_hardcover(data, log=print):
    series, standalone = library(data)
    groups = [synopsis.candidates(s) for s in series] + [[b['a']] for b in standalone]
    found = hardcover.by_asin(a for g in groups for a in g)
    log(f'hardcover: knows {sum(any(a in found for a in g) for g in groups)} of {len(groups)} series and books')

    keep_genres(data, series, standalone, found, log)
    cache, today, found_now = synopsis.load(data), datetime.date.today().isoformat(), {}
    for asin, book in found.items():
        text = synopsis.clean(book.get('description'))
        if text and not (cache.get(asin) or {}).get('text'): found_now[asin] = {'text': text, 'at': today}
    db.put(data, 'synopses', found_now)

    readers, before = marks.readers(data), db.read(data, 'recommendations', {})
    recs = {r: recommend(series, standalone, found, list(found.values()), marks.state(data, r), readers, r) for r in marks.ids(data)}
    for r in recs:   # what somebody dismissed is no longer suggested, but the page lists it, to bring it back
        ov = marks.state(data, r)['overrides']
        recs[r] += [b for b in before.get(r, []) if (ov.get(b['k']) or {}).get('hidden')]
    db.write(data, 'recommendations', recs)
    log('hardcover: recommendations', {r: len(v) for r, v in recs.items()})

def _named(book, title):
    """The series of that name among those the book is in."""
    rows = [r['series'] for r in book.get('book_series') or [] if r.get('series')]
    return next((s['id'] for s in rows if sets.bare(s['name']) == sets.bare(title)), None)

def behind(data, log=print, only_printed=False):
    """For a series Amazon does not name, made of an omnibus, by a reader or of printed books: how many books it has, which
    are announced, and one that leads to its page at Amazon. only_printed: the series of printed books not looked up yet."""
    today, old, printed = datetime.date.today(), db.table(data, 'series_behind'), physical.books(data)
    sids = {physical.asin(id): p['sid'] for id, p in printed.items() if p.get('sid')}   # Hardcover said which series, when it was added
    made = [s for s in library(data)[0] if s.get('made') and (not only_printed or s['k'] not in old and any(b['a'] in sids for b in s['books']))]
    if not made: return
    found = hardcover.by_asin(b['a'] for s in made for b in s['books'] if not physical.is_printed(b['a']))
    waits = lambda e: e and not e.get('id') and today - datetime.date.fromisoformat(e['at']) < covers.MISS_TTL
    ids = {}
    for s in made:
        was = old.get(s['k']) or {}
        ids[s['k']] = (was.get('id') or next((sids[b['a']] for b in s['books'] if b['a'] in sids), None)
                       or next((i for b in s['books'] if (i := _named(found.get(b['a']) or {}, s['t']))), None)
                       or (None if waits(was) else hardcover.series_named(s['t'], s['au'])))
    books, now = hardcover.books_of(dict.fromkeys(i for i in ids.values() if i)), {}
    for key, id in ids.items():
        was, whole = old.get(key) or {}, [b for b in books.get(id, []) if float(b['at']).is_integer() and b['at'] >= 1]
        out = int(max((b['at'] for b in whole if b['date'] and b['date'] <= today.isoformat()), default=0)) or None
        if not id and waits(was): continue   # the day it was last looked for has to stay
        pre = {str(int(b['at'])): b['date'] for b in whole if re.fullmatch(r'\d{4}-\d\d-\d\d', b['date']) and b['date'] > today.isoformat()}
        now[key] = {'id': id, 'first': was.get('first') or next((b['asin'] for b in whole if b['asin']), None), 'n': out, 'held': was.get('held') or out, 'at': today.isoformat(), **({'pre': pre} if pre else {})}
    db.put(data, 'series_behind', now)
    log(f'hardcover: knows the series of {sum(bool(i) for i in ids.values())} of {len(made)} that Amazon does not name')

def dead_links(data, log=print):
    """Hardcover's page, and synopsis, for the library's books that Amazon has dropped or does not describe."""
    series, standalone = library(data)
    links, cache, today = db.table(data, 'hardcover_links'), synopsis.load(data), datetime.date.today()
    books = {b['a']: (b['t'], b.get('au') or s.get('au')) for s in series for b in s['books']}
    books.update({b['a']: (b['t'], b.get('au')) for b in standalone})
    look = covers.dead(data) | {a for a, e in cache.items() if not e.get('text')}
    fresh = lambda e: e and (e['slug'] or today - datetime.date.fromisoformat(e['at']) < covers.MISS_TTL)
    todo = [a for a in sorted(look) if a in books and not fresh(links.get(a))]
    known = hardcover.by_asin(todo)
    for a in todo:
        book = known.get(a) or hardcover.by_title(*books[a]) or {}
        links[a] = {'slug': book.get('slug'), 'at': today.isoformat()}
        db.put(data, 'hardcover_links', {a: links[a]})
        text = synopsis.clean(book.get('description'))
        if text and not (cache.get(a) or {}).get('text'): db.put(data, 'synopses', {a: {**(cache.get(a) or {'at': today.isoformat()}), 'text': text}})
    log(f"hardcover: found {sum(bool(links[a]['slug']) for a in todo)} of {len(todo)} books that Amazon dropped or does not describe")

def wanted(data):
    """What needs a synopsis, unfiled first: that is where it helps to decide."""
    series, standalone = library(data)
    readers = marks.readers(data)
    rows = [(s['k'] in readers or any(b['a'] in readers for b in s['books']), s.get('last') or '', synopsis.candidates(s)) for s in series]
    rows += [(b['a'] in readers, b.get('d') or '', [b['a']]) for b in standalone]
    rows.sort(key=lambda r: r[1], reverse=True)
    return [r[2] for r in sorted(rows, key=lambda r: r[0])]

def run(data, limit=200):
    """limit: how many of Amazon's book pages are read at most."""
    if not db.read(data, 'series'): return
    note, problems = data / hardcover.BROKEN, []
    def try_hardcover(work):   # Amazon can still be asked, and the pages keep what they had
        try: work(data)
        except Exception as e:
            print('hardcover: failed:', e)
            problems.append(f'{datetime.date.today()} {type(e).__name__}: {e}\n')
    signed_in = hardcover.sign_in(data)
    if signed_in: try_hardcover(from_hardcover)
    if signed_in:
        try_hardcover(behind)
        try: sync.follow(data, None)
        except Exception as e: print('series pages: failed:', e)   # the next weekly sync asks again
    synopsis.from_amazon(data, wanted(data), limit)
    if signed_in and not problems: try_hardcover(dead_links)   # after Amazon, which finds the dead ones
    if problems: note.write_text(''.join(problems))
    elif signed_in:
        note.unlink(missing_ok=True)
        db.write(data, 'hardcover', {'set': True, 'at': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')})
