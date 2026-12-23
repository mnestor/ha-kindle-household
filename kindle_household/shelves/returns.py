"""Give one borrowed book back: the one a shelf page asked for (marks.ask_return), when now.py says so.

The request is the one Amazon's own Content and Devices page makes (recorded 2026-12-23), by the number of the loan,
which is looked up fresh every time. Where its readers were in the book is kept first. How it went is kept as
last_return: {asin, ok, text, ask}; with ask the page asks again whether to go on.
"""
import datetime, json, time
from . import accounts, amazon, collections_, db, marks, places

LOOKS, WAIT = 3, 3   # how often, and seconds apart, Amazon's list is read until the book is off it

class No(Exception):
    def __init__(self, text, ask=False): super().__init__(text); self.ask = ask

def readers(data, asin):
    known = marks.readers(data)
    for doc in db.table(data, 'pages').values():
        for key, row, books in [(s['k'], s, s['books']) for s in doc['series']] + [(b['a'], b, [b]) for b in doc['standalone']]:
            if any(asin in (b['a'], *b.get('also', [])) for b in books): return known.get(key) or row.get('by', [])
    return []

def keep_places(data, asin, place, log):
    """The place of everybody who reads it and has a Kindle app here; of the first person also when nobody filed it."""
    if accounts.shared(data): return
    people = marks.people(data); first = people[0]['id']
    who, apps = readers(data, asin) or [first], places.apps(data)
    for p in people:
        if p['id'] not in who or p['id'] != first and p['id'] not in apps: continue
        try: at = place(places.app(data, p['id'], first), asin)
        except Exception as e:
            log('return: no place:', p['id'], type(e).__name__, e)
            raise No(f"Where {p['name']} is in this book could not be read, so it was not returned.", ask=True)
        if at is None: continue   # never opened
        known = places.load(data, p['id']); places.note(known, asin, at, datetime.date.today()); places.keep(data, p['id'], {asin: known[asin]})

def give_back(data, session, place, asin, sure, log):
    account = amazon.Account(session)
    loan = lambda: next((i for i in amazon.listing(session, account.csrf, itemStatusList=['Active'], originTypes=['KindleUnlimited']) if i['asin'] == asin), None)
    item = loan()
    if not item: raise No('Amazon does not list this book as borrowed any more. “Get new books” brings the page up to date.')
    if not item.get('lendingId'): raise No('Amazon does not let this account return it. It may be borrowed on the other account.')
    if not sure: keep_places(data, asin, place, log)
    try: account.ask('ReturnKULoan', {'returnLoanID': item['lendingId']}, tries=1)
    except amazon.Refused: raise No('Amazon refused to take it back.')
    except (OSError, ValueError) as e: log('return: no clear answer:', type(e).__name__, e)   # the list tells
    for _ in range(LOOKS):
        time.sleep(WAIT)
        if not loan(): break
    else: raise No('Amazon still lists it as borrowed. Look again in a few minutes.')
    known, again = db.read(data, 'devices'), False
    for i in known['own']:
        if i['a'] == asin and i['ot'] == 'Ku':
            i['st'] = 'Revoked'
            again = collections_.returned(data, i) or again
    db.write(data, 'devices', known)
    if again: marks.ask(data, marks.KINDLE)   # a minute later, when Amazon is done taking it out
    return f"Returned {item['title']}."

def run(data, session, place, log=print):
    want = json.loads(marks.asked(data, marks.RETURN))
    out = {'asin': want['asin'], 'ok': False, 'ask': False}
    try: out.update(ok=True, text=give_back(data, session, place, want['asin'], want['sure'], log))
    except No as e: out.update(text=str(e), ask=e.ask)
    except amazon.NotSignedIn: out.update(text='The Amazon sign-in no longer works, so it was not returned.')
    db.write(data, 'last_return', out)
    log('return:', want['asin'], out['text'])
    return 0 if out['ok'] else 1
