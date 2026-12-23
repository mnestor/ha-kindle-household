"""The daily look at the sign-in: one small question to Your Books and one to Manage Your Content.

So a lost sign-in is noticed within a day instead of on sync day. The first failed check mails once; later ones stay
quiet. While signed in it also looks where everybody is in their books and makes the pages again.
"""
from . import accounts, amazon, mail_releases, marks, pages, places
from .amazon import log

def lost(data, person, why, dry_run=False):
    log('NOT SIGNED IN —', why)
    known = accounts.load(data).get(person, {}).get('ok') is False
    if not dry_run: accounts.note(data, person, False, why)
    if known: return log('already said — no mail')
    subject = 'Series shelf: Amazon sign-in lost'
    text = f'Amazon no longer accepts the connected Kindle app ({why}).\n\nOpen Settings in the app and connect it again. New books and the weekly sync wait until then.\n'
    mail = mail_releases.server(data)
    if dry_run or not mail or not mail.get('to'): print(subject); print(text); return print('(nothing sent)')
    mail_releases.send(mail, subject, text); log('sent:', subject)

def run(data, dry_run=False):
    """0 ok, 3 not signed in, 1 other failure."""
    people = marks.ids(data)
    if not people or not places.app(data, people[0], people[0]).exists(): log('no Amazon account connected yet'); return 0
    try:
        session = amazon.Session(data)
        n = amazon.check(session)
    except amazon.NotSignedIn as e: lost(data, people[0], str(e)[:200], dry_run); return 3
    except Exception as e: log('check failed:', type(e).__name__, str(e)[:200]); return 1   # try again tomorrow
    log('session ok —', n, 'titles')
    if dry_run: return 0
    accounts.note(data, people[0], True)
    places.update(data, lambda file: amazon.Kindle(file, session), log=log)
    pages.rebuild(data)
    return 0
