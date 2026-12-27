"""Several books of a series in one: an omnibus, a box set, "The Complete Series". What its title and description say is inside."""
import re

WORDS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10, 'eleven': 11, 'twelve': 12}
MOST = 200   # books in one; a longer range is something else, like years

_RANGE = r'\b(?:books?|vol(?:ume)?s?\.?|missions)\s+(\d{1,4})\s*(-|–|—|to|through|&|and)\s*(\d{1,4})\b'
# Not "The Complete First Series", which is a part, nor "The Complete Guide".
_WHOLE = r"(?:\bthe\s+)?\bcomplete\s+(?!first|second|third|short)(?:[\w.'’&-]+\s+){0,3}?(?:series|collection|saga|trilogy|compilation|mysteries|box)\b"
_BOX = r'\b(?:super |mega )?(?:box(?:ed)?[ -]?sets?|omnibus)\b'
_COUNT = r'(\d{1,2}|' + '|'.join(WORDS) + ')'
_COUNTS = [rf'\bcomplete {_COUNT}[- ](?:book|volume|novel)', rf'\ball {_COUNT} (?:books|volumes|novels)', rf'\b{_COUNT}-in-(?:1|one)\b', rf'\bfirst {_COUNT} (?:books|volumes|novels)']
_CRAFT = r'\b(?:recipes?|diets?|cook\w*|guides?|beginners?)\b'   # these are sold as sets too, and are no story
OF_SETS = re.compile(r'\b(?:box(?:ed)?[ -]?sets?|bundle[sd]?|collections?|omnibus(?:es)?)\b', re.I)   # a series whose numbers are the sets

def span(title):
    """(first, last) of the books the title names, or None."""
    m = re.search(_RANGE, title or '', re.I)
    if not m: return None
    first, last = int(m[1]), int(m[3])
    if m[2].lower() in ('&', 'and') and last != first + 1: return None
    return (first, last) if first < last <= first + MOST else None

def whole(title): return bool(re.search(_WHOLE, title or '', re.I))

def count(title, text):
    """How many books it says are inside, or None."""
    for words in (title or '', text or ''):
        for pattern in _COUNTS:
            if m := re.search(pattern, words, re.I): return WORDS.get(m[1].lower()) or int(m[1])

def is_set(title): return bool(whole(title) or span(title) or re.search(_BOX, title or '', re.I))

def stands_for(title):
    """The name of the series a set is about, when that is all there is in front of the words that make it one. Behind
    a subtitle ("Her Words: A Mystery Boxset") it is a set of unrelated books."""
    marks = [m.start() for p in (_RANGE, _WHOLE, _BOX) if (m := re.search(p, title, re.I))]
    if not marks or re.search(_CRAFT, title, re.I): return None
    name = title[:min(marks)].strip(' :,-–—(')
    return name if len(name) > 2 and ':' not in name else None

def bare(name): return re.sub(r'\W+', ' ', re.sub(r'\b(?:series|saga|trilogy)\s*$', '', name.strip().lower())).strip()

def _plain(name): return re.sub(r'^(?:the|a|an) ', '', bare(name))

def holds(of_sets, title, name):
    """Whether a series of sets ("Road Collections"), or the title of one of its sets, is about the series of that name."""
    short, full = _plain(OF_SETS.sub('', of_sets)), _plain(name)
    if len(full) < 3: return False
    return bool(short) and (full == short or full.startswith(short + ' ')) or f' {full} ' in f" {bare(title or '')} "

def writer(authors): return re.sub(r'\W+', ' ', re.split('[;,]', authors or '')[0].lower()).strip()
