"""What the books are about: ASIN -> {text, at}.

Hardcover answers first (enrich.py); from_amazon() reads the rest from the book pages, which also have the
Kindle Unlimited books Hardcover does not know. A series is described by its first book.
"""
import re
from html.parser import HTMLParser
from . import amazon, covers, db

BROKEN = 'synopses-broken.txt'
SHOWN = 700   # characters that go into the page; both pages carry every series
_BOX = 'id="bookDescription_feature_div"'
_NEAR = 60000   # how much of the page after _BOX to read: a description, not the megabyte after it

def load(data): return db.table(data, 'synopses')

class _Text(HTMLParser):
    """The text of a piece of HTML, one line per paragraph. With `box`, only of the div with that id."""
    BREAKS = {'p', 'div', 'br', 'li', 'ul', 'ol', 'h1', 'h2', 'h3', 'h4'}
    def __init__(self, box=None):
        super().__init__()
        self.box, self.out, self.depth, self.inside, self.skip, self.quiet = box, [], 0, None if box else 0, None, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'div':
            self.depth += 1
            if self.box and self.inside is None and a.get('id') == self.box: self.inside = self.depth
            if self.skip is None and 'a-expander-header' in (a.get('class') or ''): self.skip = self.depth   # "Read more"
        if tag in ('script', 'style'): self.quiet = tag
        if tag in self.BREAKS: self.out.append('\n')

    def handle_endtag(self, tag):
        if tag == self.quiet: self.quiet = None
        if tag in self.BREAKS: self.out.append('\n')
        if tag == 'div':
            if self.skip == self.depth: self.skip = None
            if self.box and self.inside == self.depth: self.inside = -1   # past it
            self.depth -= 1

    def handle_data(self, data):
        if self.inside is not None and self.inside >= 0 and self.skip is None and not self.quiet:
            self.out.append(re.sub(r'\s+', ' ', data))

def _lines(text):
    return '\n'.join(x for x in (re.sub(r'\s+', ' ', line).strip() for line in text.split('\n')) if x) or None

def _read(html, box=None):
    p = _Text(box); p.feed(html); p.close()
    return _lines(''.join(p.out))

def find(page):
    """The description on an Amazon book page, or None."""
    at = page.find(_BOX)
    return None if at < 0 else _read(page[page.rfind('<', 0, at):at + _NEAR], 'bookDescription_feature_div')

def clean(text):
    """A description from Hardcover: some are HTML, some are not."""
    if not text: return None
    return _read(text) if re.search(r'</?[a-zA-Z][^<>]*>', text) else _lines(text)

def shorten(text):
    if not text or len(text) <= SHOWN: return text
    return re.sub(r'[\s,;:.–—-]+$', '', text[:SHOWN].rsplit(None, 1)[0]) + '…'

def candidates(series):
    """The books that can speak for a series: book 1, owned or not, then the earliest one owned."""
    first = next((b['a'] for b in series['books'] if b.get('p') == 1), None) or ((series.get('it') or {}).get('1') or [None])[0]
    owned = min(series['books'], key=lambda b: (b['p'] if b.get('p') is not None else 9999, b.get('d') or ''), default={}).get('a')
    return [a for a in dict.fromkeys([first, owned]) if a]

def pick(cache, asins):
    return next((t for a in asins if (t := (cache.get(a) or {}).get('text'))), None)

def _describe(asin, page):
    at = page.lower().find('description')
    return f'{covers.about(asin, page)}: no known description markup\n{page[max(0, at - 200):at + 1500]}\n'

def from_amazon(data, todo, limit=150, log=amazon.log):
    """Read the book pages for the entries of `todo` (each a list from candidates()) without a synopsis."""
    cache = load(data)
    asins = []
    for books in todo:
        if pick(cache, books): continue
        asins += [a for a in books if not covers.known(cache.get(a), 'text')][:1]
    return covers.crawl(data, asins, cache, 'synopses', field='text', find=find, describe=_describe, broken=BROKEN,
                        name='synopses', limit=limit, log=log)
