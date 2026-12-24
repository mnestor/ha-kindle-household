"""What no longer counts of the things a reader put away, by what is asked. One rule for all of it would be wrong:
a finished series can get a new book, and a paused one is waited with, not given up."""

SHELF = ('finished', 'paused', 'dropped')         # not under Reading; a menu entry of its own (page-items.js has the same)
COLLECTION = ('dropped', 'paused', 'hidden')      # a Kindle collection of its own; what is finished stays with the rest, to find it again
NOTHING_NEXT = ('dropped', 'finished')            # no next book to show a cover of, and no place in a book to look up
NO_NEWS = ('dropped', 'paused')                   # no mail about it; of a finished series the next book is news

def of(mark, statuses):
    """Whether a mark puts it away in this sense. Hidden always does."""
    return bool(mark.get('hidden')) or mark.get('status') in statuses
