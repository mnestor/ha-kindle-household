"""Questions to Hardcover's book database (https://docs.hardcover.app/api). Needs a token with read:catalog
only, from the app's configuration in Home Assistant. Limits: 60 questions a minute, 5,000 a day."""
import json, re, time, urllib.error, urllib.request
from . import config, sets

URL = 'https://api.hardcover.app/v1/graphql'
BROKEN = 'hardcover-broken.txt'
BATCH = 50
PAUSE = 1.1
_token = None

class Refused(Exception):
    """Hardcover did not accept the token: expired, withdrawn or without read:catalog."""

def sign_in(data):
    """Read the token. False when there is none."""
    global _token
    _token = (config.options(data).get('hardcover_token') or '').removeprefix('Bearer ').strip()   # their page copies it with the word in front
    return bool(_token)

def ask(query, variables):
    body = json.dumps({'query': query, 'variables': variables}).encode()
    for attempt in range(3):
        time.sleep(PAUSE)
        req = urllib.request.Request(URL, data=body, headers={
            'Content-Type': 'application/json', 'Authorization': f'Bearer {_token}', 'User-Agent': 'kindle-shelves/1.0'})
        try:
            with urllib.request.urlopen(req, timeout=45) as r: doc = json.load(r)
            break
        except urllib.error.HTTPError as e:
            if e.code in (401, 403): raise Refused(f'{e.code} {e.read(300).decode("utf-8", "replace")}') from None
            if e.code not in (429, 503) or attempt == 2: raise
            time.sleep(20 * (attempt + 1))
    if doc.get('errors') or doc.get('error'): raise RuntimeError('Hardcover: ' + json.dumps(doc.get('errors') or doc['error'])[:300])
    return doc['data']

BOOK = '''id title slug description rating compilation release_date canonical_id cached_similar_book_ids
  image { url } contributions { contribution author { name } } default_ebook_edition { asin }
  book_series { position featured series { id name } }'''

def _batches(items):
    items = list(dict.fromkeys(items))
    return [items[i:i + BATCH] for i in range(0, len(items), BATCH)]

def by_asin(asins):
    """{asin: book}; of several editions with one ASIN, one whose book has a description."""
    out = {}
    for some in _batches(asins):
        for e in ask('query ByAsin($asins: [String!]) { editions(where: {asin: {_in: $asins}}) { asin book { %s cached_tags } } }' % BOOK, {'asins': some})['editions']:
            if e['book'] and (e['asin'] not in out or not out[e['asin']].get('description')): out[e['asin']] = e['book']
    return out

def genres(book):
    """[[genre, votes], ...] from Hardcover's readers, the most votes first."""
    return [[t['tag'], t.get('count') or 1] for t in (book.get('cached_tags') or {}).get('Genre') or []][:10]

def name(title): return re.sub(r'\W+', ' ', re.split(r'[:(]', title or '')[0].lower()).strip()

def by_title(title, author):
    """The book as the search has it (slug, description), or None. For books without a matching ASIN."""
    words = re.split(r'[;,]', author or '')[0].split()
    if not words or not name(title): return None
    found = ask('query ByTitle($q: String!) { search(query: $q, query_type: "Book", per_page: 5) { results } }', {'q': f'{name(title)} {words[-1]}'})
    numbers = lambda t: set(re.findall(r'\d+', t))
    for hit in found['search']['results'].get('hits') or []:
        d = hit['document']
        if name(d['title']) == name(title) and words[-1].lower() in ' '.join(d.get('author_names') or []).lower() \
           and numbers(d['title']) <= numbers(title): return d   # volumes 4-6 are not volumes 1-5
    return None

def by_id(ids):
    out = {}
    for some in _batches(ids):
        for b in ask('query ById($ids: [Int!]) { books(where: {id: {_in: $ids}}) { %s } }' % BOOK, {'ids': some})['books']: out[b['id']] = b
    return out

def series_named(title, author):
    """The id of the series of that name by that author, or None."""
    found = ask('query Series($q: String!) { search(query: $q, query_type: "Series", per_page: 10) { ids results } }', {'q': title})['search']
    for id, hit in zip(found.get('ids') or [], found['results'].get('hits') or [], strict=False):
        d = hit['document']
        if sets.bare(d['name']) == sets.bare(title) and sets.writer(d.get('author_name')) == sets.writer(author): return int(id)
    return None

def books_of(series_ids):
    """{series id: [{at: place, date: when it came out, asin}]}, the most shelved book of each place, no sets."""
    out = {}
    for id in series_ids:
        rows = ask('''query Books($id: Int!) { book_series(where: {series_id: {_eq: $id}, compilation: {_eq: false}, position: {_is_null: false}, book: {canonical_id: {_is_null: true}}},
          distinct_on: position, order_by: [{position: asc}, {book: {users_count: desc}}]) { series_id position book { title release_date default_ebook_edition { asin } } } }''', {'id': id})['book_series']
        out[id] = [{'at': r['position'], 'date': r['book'].get('release_date') or '', 'asin': (r['book'].get('default_ebook_edition') or {}).get('asin')} for r in rows]
    return out

def first_books(series_ids):
    """{series id: its book 1}, the most shelved one where a series lists several."""
    out = {}
    for some in _batches(series_ids):
        rows = ask('''query First($ids: [Int!]) { book_series(where: {series_id: {_in: $ids}, position: {_eq: 1}, book: {canonical_id: {_is_null: true}, compilation: {_eq: false}}},
          order_by: {book: {users_count: desc}}) { series_id book { %s } } }''' % BOOK, {'ids': some})['book_series']
        for r in rows: out.setdefault(r['series_id'], r['book'])
    return out
