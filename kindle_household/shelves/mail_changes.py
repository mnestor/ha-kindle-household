"""Email a digest of what the weekly shelf sync changed, at the end of the weekly run.

An HTML digest in the same card style as mail_releases.py: new series, series whose next book is now out, newly
announced pre-orders, new-title count. Plain-text alternative included. Goes through the same mail
server. When the sync failed (rc != 0) it mails the failure instead. Sends nothing when the sync was
fine and nothing changed.
"""
import datetime, html, urllib.parse
from . import away, collections_, covers, db, hardcover, mail_releases as nr, marks, places, standalone, synopsis

BROKEN = {covers.BROKEN: 'New covers cannot be fetched: Amazon changed its book pages.',
          synopsis.BROKEN: 'New synopses cannot be fetched: Amazon changed its book pages.',
          places.BROKEN: 'Where somebody is in their books could not be read from Amazon.',
          collections_.BROKEN: 'The Kindle collections could not be brought up to date.',
          hardcover.BROKEN: 'Hardcover did not answer, so recommendations are not updated. Its token may have expired: it is in the configuration of the app in Home Assistant.'}
FONT = "'Avenir Next','Segoe UI',Helvetica,Arial,sans-serif"

def series_index(data):
    """Series by title. The first person's page goes before the others where both have one."""
    pages = db.table(data, 'pages')
    return {s['t'].lower(): s for person in reversed(marks.ids(data)) for s in pages.get(person, {}).get('series', [])}

def given_up(data, idx):
    """Titles that every reader they belong to has dropped, paused or hidden."""
    readers = marks.readers(data)
    marked = {p: marks.state(data, p)['overrides'] for p in marks.ids(data)}
    def gone(s):
        return all(away.of(marked[r].get(s['k']) or {}, away.NO_NEWS) for r in readers.get(s['k']) or s.get('by') or marked)
    return {t for t, s in idx.items() if gone(s)}

def book_link(series, num, asin):
    if asin: return f'https://www.amazon.com/dp/{asin}?nodl=1'
    return 'https://www.amazon.com/s?i=digital-text&nodl=1&k=' + urllib.parse.quote_plus(f'{series} book {num}')

def row(idx, title, num, label, date=None):
    """One card record: cover/asin from a reader's page when the series is on the shelf."""
    s = idx.get(title.lower()) or {}
    info = {}
    for src in (s.get('coming'), s.get('nextb')):
        if src and str(src.get('num')) == str(num): info = src; break
    if not info.get('asin') and s.get('it', {}).get(str(num)):
        info = dict(info, asin=s['it'][str(num)][0], title=info.get('title') or s['it'][str(num)][1])
    return {'label': label, 'series': title, 'book': num, 'of': s.get('n') or '?', 'have': s.get('have') or 0,
            'author': (s.get('au') or '').split(';')[0].split(',')[0].strip(), 'genre': s.get('g', ''),
            'title': html.unescape(html.unescape(info.get('title') or f'{title} {num}')),
            'img': f"https://m.media-amazon.com/images/I/{info['img']}._SY400_.jpg" if info.get('img') else None,
            'link': book_link(title, num, info.get('asin')), 'date': date, 'asin': info.get('asin')}

def collect(ch, idx, data=None):
    sections = []
    if data:
        skip = given_up(data, idx)
        ch = {k: [x for x in v if (x if isinstance(x, str) else x.get('title', '')).lower() not in skip] if isinstance(v, list) else v for k, v in ch.items()}
    new = ch.get('new_series') or []
    if new:
        sections.append(('New series', [row(idx, (s if isinstance(s, str) else s.get('title', '?')), 1, 'New series') for s in new]))
    out = ch.get('next_book_out') or []
    if out:
        sections.append(('Next book now out', [row(idx, s['title'], s['next'], f"Out now · series at {s.get('published', '?')}") for s in out]))
    listed = ch.get('next_book_listed') or []
    if listed:
        sections.append(('Next book listed', [row(idx, s['title'], s['next'], f"Out or announced, Amazon's page could not be read · series at {s.get('published', '?')}") for s in listed]))
    ann = ch.get('announced') or []
    if ann:
        ann = sorted(ann, key=lambda a: nr.parse_date(a.get('date', '')) or datetime.date.max)
        sections.append(('New pre-orders', [row(idx, s['title'], s['book'], f"Pre-order · {s.get('date', 'date TBA')}", s.get('date')) for s in ann]))
    if data:   # fill covers the series pages didn't have, from the per-book cache (fetching what's missing)
        rows = [r for _, rs in sections for r in rs if not r['img'] and r['asin']]
        cache = covers.ensure(data, [r['asin'] for r in rows])
        for r in rows:
            i = covers.img(data, r['asin'], None, cache)
            if i: r['img'] = f'https://m.media-amazon.com/images/I/{i}._SY400_.jpg'
    n = sum(len(rows) for _, rows in sections)
    return n, sections

def card(r):
    e = html.escape
    cover = (f'<a href="{e(r["link"])}"><img src="{e(r["img"])}" width="120" alt="" style="display:block;width:120px;height:auto;border-radius:4px;box-shadow:0 2px 8px rgba(0,0,0,.18)"></a>' if r['img']
             else '<div style="width:120px;height:160px;background:#e3e9e6;border-radius:4px"></div>')
    meta = ' · '.join(x for x in [e(r['author']), e(r['genre'])] if x)
    return f'''
<table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="margin:0 0 14px;background:#ffffff;border:1px solid #d5ddd9;border-radius:6px">
  <tr>
    <td width="136" valign="top" style="padding:16px 0 16px 16px">{cover}</td>
    <td valign="top" style="padding:16px 18px 16px 6px;font-family:{FONT};color:#16201d">
      <div style="font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#a65f00;margin:2px 0 6px">{e(r["label"])}</div>
      <div style="font-size:19px;font-weight:700;line-height:1.25;margin:0 0 4px"><a href="{e(r["link"])}" style="color:#16201d;text-decoration:none">{e(r["title"])}</a></div>
      <div style="font-size:14px;color:#63706c;margin:0 0 6px">{e(r["series"])} · Book {e(str(r["book"]))} of {e(str(r["of"]))}</div>
      <div style="font-size:13px;color:#63706c;margin:0 0 14px">{meta}{' · ' if meta else ''}you have {e(str(r["have"]))} of {e(str(r["of"]))}</div>
      <a href="{e(r["link"])}" style="display:inline-block;background:#0e6f66;color:#ffffff;text-decoration:none;font-weight:700;font-size:14px;padding:9px 14px;border-radius:5px">Open on Kindle ↗</a>
    </td>
  </tr>
</table>'''

def render(sections, ch, st, mail):
    e = html.escape
    when = (st.get('finished') or '')[:10]
    body = []
    for name, rows in sections:
        body.append(f'<div style="font-family:{FONT};font-size:13px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#63706c;margin:18px 4px 10px">{e(name)}</div>')
        body += [card(r) for r in rows]
    extra = f"{ch['new_titles']} new title{'s' if ch['new_titles'] != 1 else ''} in the library · " if ch.get('new_titles') else ''
    page = f'''<!doctype html><html><body style="margin:0;padding:0;background:#f1f4f2">
<table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="background:#f1f4f2"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="max-width:560px">
  <tr><td style="font-family:{FONT};padding:0 4px 4px">
    <div style="font-size:24px;font-weight:700;letter-spacing:-.02em;color:#16201d">This week on your shelf</div>
    <div style="font-size:14px;color:#63706c;margin-top:4px">Sync {e(when)} · {extra}{st.get('titles', '?')} titles · {st.get('series', '?')} series · {st.get('preorders', '?')} pre-orders</div>
  </td></tr>
  <tr><td>{''.join(body)}</td></tr>
  <tr><td style="font-family:{FONT};font-size:12px;color:#63706c;padding:10px 4px 0">
    {nr.open_link(mail, 'color:#0e6f66')}sent after the weekly Amazon sync.
  </td></tr>
</table></td></tr></table></body></html>'''
    text = ''
    for name, rows in sections:
        text += name.upper() + '\n' + '\n'.join(f"  {r['series']} — book {r['book']} of {r['of']} ({r['label']}) · you have {r['have']}\n  {r['link']}" for r in rows) + '\n\n'
    text += f"{extra}sync {when} · {st.get('titles', '?')} titles · {st.get('series', '?')} series · {st.get('preorders', '?')} pre-orders\n{(mail or {}).get('link', '')}\n"
    return text, page

def run(data, rc=0, dry_run=False):
    """rc: how the sync ended."""
    mail = nr.server(data)
    st, page = db.read(data, 'last_sync', {}), None
    if rc:
        error = st.get('error')
        if rc == 3: subject, text = 'Kindle household: connect Amazon again', nr.lost() + (f'\nWhat Amazon said: {error}\n' if error else '')
        else:
            subject = 'Kindle household: this week’s new books are missing'
            text = ('Your library at Amazon could not be read to the end this week. What is on your shelf stays as it is.\n\n'
                    'It is tried again next week. To try now, open Kindle' + standalone.inside() + ' and press “Get new books”.\n'
                    + (f'\nWhat went wrong: {error}\n' if error else '') + 'The log of the app says more.\n')
    else:
        ch = db.read(data, 'changes', {})
        n, sections = collect(ch, series_index(data), data)
        broken = [f'{what} See Settings in the app.' for f, what in BROKEN.items() if (data / f).exists()]
        if n == 0 and not ch.get('new_titles') and not broken: return print('nothing changed — no email')
        text, page = render(sections, ch, st, mail)
        subject = f'Kindle household: {n} change{"s" if n != 1 else ""} this week'
        if broken:
            warn = '<br>'.join(broken)
            text = '\n'.join(broken) + '\n\n' + text
            page = page.replace('<tr><td align="center"', f'<tr><td align="center" style="font-family:{FONT};font-size:14px;color:#a65f00;padding:16px 12px 0">{warn}</td></tr><tr><td align="center"', 1)
    if dry_run or not mail or not mail.get('to'):
        print(subject); print(text); return print('(dry run — nothing sent)' if dry_run else '(nobody to send it to — nothing sent)')
    nr.send(mail, subject, text, page)
    print('sent:', subject)
