"""Each reader's page as data: the series and books they read, what nobody filed, and what Amazon and Hardcover say about them."""
import collections, copy, re
from . import accounts, amazon, covers, db, marks, physical, places, synopsis

RULES = [
    ('LitRPG', r'litrpg|gamelit|game ?lit|gaming fantasy|mage gaming|role.?playing|video game'),
    ('Cultivation', r'cultivation|xianxia|wuxia'),
    ('Cozy Mystery', r'cozy (animal |culinary |crafts |paranormal )?mystery|cozy'),
    ('Space Opera', r'space opera|galactic empire|space fleet|space marine|space exploration|first contact|alien invasion|colonization|space cor'),
    ('Military SF', r'military science fiction|military sci'),
    ('Post-Apocalyptic', r'post-apocalyptic|apocalyptic|dystopian'),
    ('Time Travel', r'time travel'),
    ('Cyberpunk', r'cyberpunk|androids|artificial intelligence'),
    ('Superhero', r'superhero'),
    ('Urban Fantasy', r'urban fantasy|paranormal & urban|witches & wizards|vampire|werewolves|shifter|psychics|ghosts'),
    ('Paranormal Romance', r'paranormal romance|romantic fantasy|fantasy romance|shifter romance'),
    ('Romance', r'romance'),
    ('Epic Fantasy', r'epic fantasy|sword & sorcery|arthurian|dragons'),
    ('Dark Fantasy', r'dark fantasy|horror'),
    ('Mystery', r'mystery|detective|crime'),
    ('Thriller', r'thriller|suspense|espionage'),
    ('Humor', r'humorous|satire'),
    ('Historical', r'historical'),
    ('YA', r'teen|young adult'),
    ('Sci-Fi', r'science fiction'),
    ('Fantasy', r'fantasy|fairy tale|myth'),
    ('Nonfiction', r'non-?fiction|memoir|self-help|business|health|cook|history|computer|science & math|biograph|religion|politics|reference|education|craft|travel'),
]
def genre_for(genre):
    if not genre or genre.get('error'): return None, []
    cats = [c for c in (genre.get('r') or []) if c] + [c for c in (genre.get('c') or []) if c not in ('Kindle Store', 'Kindle eBooks', 'Books')]
    hay = ' | '.join(cats).lower()
    return next((label for label, pat in RULES if re.search(pat, hay)), None), list(dict.fromkeys(cats))[:5]

def voted_genre(tags, asins):
    """By Hardcover's readers, for what Amazon has no genre for. Only what at least a quarter as many chose as the first one:
    one of them calling a book a romance does not make it one."""
    of = next((tags[a] for a in asins if tags.get(a)), [])
    return genre_for({'r': [name for name, votes in of if votes * 4 >= of[0][1]]})

DONE = 95   # percent; a place is a guess, and books end before their last page
FORMATS = {'K': 'Kindle', 'A': 'audio', 'H': 'print'}

def plain(text): return re.sub(r'\W+', ' ', text.lower()).strip()

def bare_title(b):
    """Without the publisher or narrator some audiobooks have behind it: "Emma [Tantor]", by "..., Tantor Audio".
    Anything else in brackets may be what tells two books apart."""
    named = re.fullmatch(r'(.+?)\s*\[(.+)\]\s*', b['t'])
    credits = [plain(c) for c in re.split('[;,]', b.get('au') or '')[1:]]
    return named[1] if named and any(f'{c} '.startswith(f'{plain(named[2])} ') for c in credits) else b['t']

def editions(books, by, dead):
    """[[main, other, ...]]: the Kindle, audio and print edition of one book are separate items at Amazon. Together
    when the whole title and the first author agree ("Vol 1-3" is not "Vol 1-5") and nobody filed them apart."""
    groups = collections.OrderedDict()
    for b in books:
        author = plain(re.split('[;,]', b.get('au') or '')[0])
        groups.setdefault((plain(bare_title(b)), author) if author else b['a'], []).append(b)
    for g in groups.values():
        if len({tuple(by[b['a']]) for b in g if b['a'] in by}) > 1: yield from ([b] for b in g)
        else: yield sorted(g, key=lambda b: (b.get('bd', 'K') != 'K', b['a'] in dead))

def readers_of(key, books, by, order):
    """Who said they read it, or one of its books: those may have been filed when they stood on their own."""
    named = {p for k in (key, *(b['a'] for b in books)) for p in by.get(k, ())}
    return [p for p in order if p in named]

def read_through(s):
    """How far Amazon's read flags reach. Only believed up to the latest book held, or without a hole from book 1."""
    read = [p for b in s['books'] if b.get('read') for p in ([b['p']] if b.get('p') is not None else range(b['r'][0], b['r'][1] + 1) if b.get('r') else [])]
    if not read: return None, 0
    top, have = max(read), set(read)
    whole = all(i in have for i in range(1, int(top) + 1))
    return (top if whole or (s.get('hi') is not None and top >= s['hi']) else None), len(have)

def finish(doc, words, pictures):
    for s in doc['series']:
        s['sy'] = synopsis.shorten(synopsis.pick(words, synopsis.candidates(s)))
        # cv: position -> cover image id, for the page's next-unread thumbnail
        cv = {}
        for b in s['books']:
            i = (pictures.get(b['a']) or {}).get('img')
            if i and b.get('p') is not None: cv[str(b['p'])] = i
        for pos, it in (s.get('it') or {}).items():
            i = (it[2] if len(it) > 2 else None) or (pictures.get(it[0]) or {}).get('img')
            if i: cv.setdefault(str(pos), i)
        if not cv:   # nothing numbered: the newest book stands for the series
            i = next((i for b in sorted(s['books'], key=lambda b: b['d'], reverse=True) if (i := (pictures.get(b['a']) or {}).get('img'))), None)
            if i: cv['*'] = i
        if cv: s['cv'] = cv
        for b in s['books']:
            for k in ('r','o'):
                if not b.get(k): b.pop(k, None)
            if b.get('bd') == 'K': b.pop('bd')
        for k in ('gaps','unnum','active','audio','pre','coming','out','others','onk','rt','readn','g','cats','nextb','it','by','cv','had','sy'):
            if not s.get(k): s.pop(k, None)
    for b in doc['standalone']:
        if b.get('bd') == 'K': b.pop('bd', None)
        text = synopsis.shorten(synopsis.pick(words, [b['a'], *b.get('also', [])]))
        if text: b['sy'] = text
        i = next((i for a in [b['a'], *b.get('also', [])] if (i := (pictures.get(a) or {}).get('img'))), None)
        if i: b['cv'] = {'*': i}
    return doc

def run(data):
    """Makes the data of every reader's page, and keeps it."""
    people, by = marks.people(data), marks.readers(data)
    order = [p['id'] for p in people]
    if not order: return
    main = order[0]   # whose account the library comes from: its read flags are theirs
    whose = marks.devices(data); away = {d for d, p in whose.items() if p != main}
    account, S = db.read(data, 'devices'), db.read(data, 'series')
    one_account = accounts.shared(data)
    flagged_read = lambda i: i['rs'] == 'READ' and not one_account
    owned, by_asin = account['own'], {i['a']: i for i in account['own']}
    own_devices = {k for k, v in account['devmap'].items() if v.startswith(f"{people[0]['name']}'s") and k not in away} | {d for d, p in whose.items() if p == main}
    genres, reps = db.table(data, 'genres'), dict(db.read(data, 'genre_reps', []))
    tags = db.table(data, 'hardcover_genres')
    def tag(row, item, asins):
        genre, cats = genre_for(genres.get(item))
        if not genre:
            other, named = voted_genre(tags, asins)
            if other: genre, cats = other, named
        if genre: row['g'] = genre
        if cats: row['cats'] = cats

    shared_titles = {x.lower() for x in db.read(data, 'shared_series', [])}
    links, dead_asins = db.table(data, 'hardcover_links'), covers.dead(data)
    dead = {a: (links.get(a) or {}).get('slug') for a in sorted(dead_asins)}   # gone from Amazon -> Hardcover's name for it
    printed = physical.books(data)
    dead.update({physical.asin(id): b.get('slug') for id, b in printed.items()})   # a printed book is only on Hardcover

    def flags(a):
        i = by_asin.get(a)
        if not i: return {}
        f = {}
        if any(d in away for d in i['dev']): f['sd'] = 1          # on a device of another reader
        if any(d in own_devices for d in i['dev']): f['md'] = 1   # on one of the first reader's devices
        if i['ot'] == 'Sharing': f['sh'] = 1                      # shared from the other Amazon account
        if flagged_read(i): f['read'] = 1
        return f

    # The account has one limit for loans, so each page also gets those of books only somebody else reads.
    lent = {p: {'series': [], 'standalone': []} for p in order}
    elsewhere = {p: {'series': [], 'standalone': []} for p in order}   # the rest of what only somebody else reads
    others_of = lambda who: [p for p in order if who and p not in who]

    series = {p: [] for p in order}
    for found in S['series']:
        s = copy.deepcopy(found)
        for b in s['books']: b.update(flags(b['a']))
        tag(s, reps.get(s['k']), synopsis.candidates(s))
        shared = s['t'].strip().lower() in shared_titles
        had = shared or any(b.get('sd') or b.get('sh') for b in s['books'])
        by_main = shared or any(b.get('md') for b in s['books'])
        who = readers_of(s['k'], s['books'], by, order)
        s['by'] = who
        if who and s['k'] not in by: s['oi'] = 1   # taken from a book: the page cannot know that from the marks
        if not who: s['uf'], s['had'] = 1, 1 if had else 0   # nobody chose: on every page, in the Unfiled group
        through, flagged = read_through(s)
        others = any(p != main for p in who) if who else had
        for p in who or order:
            mine = copy.deepcopy(s)
            if p == main: mine.update(rt=None if others or shared else through, readn=0 if others or shared else flagged, others=1 if others else 0)   # a flag may be the other reader's
            else: mine.update(others=1 if by_main or main in who else 0, onk=sum(1 for b in s['books'] if b.get('sd')), rt=through, readn=flagged)
            series[p].append(mine)
        loan = any(b.get('st') == 'A' for b in s['books'])
        for p in others_of(who): (lent if loan else elsewhere)[p]['series'].append(copy.deepcopy(s))

    single = {p: [] for p in order}
    def add(b, who):
        b.update({'by': who} if who else {'uf': 1})
        for p in who or order: single[p].append(dict(b))
        for p in others_of(who): (lent if b['st'] == 'A' else elsewhere)[p]['standalone'].append(dict(b))
    # Amazon lists a book once per time it was borrowed or bought; the last one in this order is the newest.
    for group in editions({b['a']: b for b in sorted(S['standalone'], key=lambda b: b['d'])}.values(), by, dead_asins):
        b = dict(group[0], d=max(e['d'] for e in group))
        for e in group: b.update(flags(e['a']))
        if len(group) > 1:
            b['also'] = [e['a'] for e in group[1:]]
            b['f'] = list(dict.fromkeys(FORMATS.get(e.get('bd', 'K'), 'other') for e in group))
        tag(b, b['a'], [e['a'] for e in group])
        who = readers_of(b['a'], group, by, order)
        if who and b['a'] not in by: b['oi'] = 1   # set on another edition: the page cannot know that from the marks
        add(b, who)
    # books shared from the other account never appear in the first one's Your Books
    listed = {b['a'] for s in S['series'] for b in s['books']} | {b['a'] for b in S['standalone']}
    for i in owned:
        if i['ot'] == 'Sharing' and i['a'] not in listed:
            add({'a': i['a'], 't': i['t'].replace('&amp;', '&'), 'au': '', 'st': 'O', 'd': '', 'sh': 1, **({'read': 1} if flagged_read(i) else {})}, by.get(i['a'], []))
    for books in single.values(): books.sort(key=lambda b: b.get('d', ''), reverse=True)

    for p in order:
        at = places.shown(data, p, {'series': series[p], 'standalone': single[p]})
        for s in [*series[p], *({'books': [b], 'by': b.get('by', [])} for b in single[p])]:
            here = [b for b in s['books'] if b['a'] in at]
            if p != main and main in s['by']:   # the read flags are the other's; where this one is says more
                begun = [b for b in here if b.get('read') and at[b['a']].get('pc', 0) < DONE]
                for b in begun: del b['read']
                if begun and 'rt' in s: s['rt'], s['readn'] = read_through(s)
            for b in here:
                if not b.get('read'): b['at'] = at[b['a']]

    words, pictures, recommended = synopsis.load(data), covers.load(data), db.read(data, 'recommendations', {})
    pictures.update({physical.asin(id): {'img': b['img']} for id, b in printed.items() if b.get('img')})   # a whole address, of Hardcover's
    for p in people:
        id = p['id']
        total = S['total'] if id == main else len({b['a'] for s in series[id] for b in s['books']}) + len(single[id])
        doc = finish({'exported': S['exported'], 'total': total, 'series': series[id], 'standalone': single[id], 'owner': id, 'readers': [{'id': r['id'], 'name': r['name']} for r in people]}, words, pictures)
        doc.update(lent=finish(lent[id], words, pictures), dead=dead,
                   recs=[r for r in recommended.get(id, []) if r['a'] not in listed])   # one may have joined the library since they were made
        db.put(data, 'pages', {id: doc}); db.put(data, 'elsewhere', {id: finish(elsewhere[id], words, pictures)})
        amazon.log(f"shelf of {p['name']}: {len(series[id])} series, {len(single[id])} single books")
