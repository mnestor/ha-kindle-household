"""Email on the day a pre-ordered next book in a series releases, one pass per reader.

Each reader opts in under Settings, which stores {alerts, email} in their settings. It is about series they read and are
caught up on, with a dated pre-order, minus anything they marked paused, dropped or hidden. One email per release: what
was sent is noted per reader.

The mail server comes from the app's configuration (config.py): {host, port, security: none | starttls | tls, user, password,
from, to}. to: who hears of the weekly sync. link: the address of the app: in Home Assistant as the Settings page saw it, otherwise PUBLIC_URL.
"""
import datetime, html, smtplib, ssl, urllib.parse
from email.message import EmailMessage
from . import away, covers, db, marks, standalone

MONTHS = {m: i for i, m in enumerate(['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'], 1)}

# Also in the weekly mail.
def lost(): return 'Amazon has signed the app out. Open Kindle' + standalone.inside() + ', go to Settings and press “Connect Amazon again”.\n\nNew books wait until then. What is on your shelf stays as it is.\n'

def parse_date(s):
    try:
        mon, day, year = s.replace(',', '').split()
        return datetime.date(int(year), MONTHS[mon], int(day))
    except (AttributeError, KeyError, ValueError):
        return None

def server(data):
    """The mail server's settings, or None while there is none."""
    mail = db.read(data, 'mail', {})
    return {**mail, 'link': db.read(data, 'options', {}).get('link', '')} if mail.get('host') and mail.get('from') else None

def open_link(mail, style):
    link = (mail or {}).get('link')
    return f'<a href="{html.escape(link)}" style="{style}">Open the shelf</a> · ' if link else ''

def candidates(data, shelf):
    """Every caught-up series on this shelf with a dated pre-order, whatever the date."""
    d, cc = db.table(data, 'pages')[shelf], covers.load(data)
    shared = {t.lower() for t in db.read(data, 'shared_series', [])}
    marked, readers = marks.state(data, shelf)['overrides'], marks.readers(data)
    out = []
    for s in d['series']:
        c = s.get('coming')
        if not c or not c.get('date'): continue
        if s.get('others') and s['t'].lower() not in shared and shelf not in (readers.get(s['k']) or s.get('by', ())): continue   # the other's alone
        if s.get('st') != 'caught': continue   # only series they are caught up on — the pre-order really is the next book
        o = marked.get(s['k']) or {}
        if s.get('uf') and s['k'] not in readers: continue   # nobody has said it is theirs
        if shelf not in readers.get(s['k'], [shelf]): continue   # only the other's since the last rebuild
        if away.of(o, away.NO_NEWS): continue
        d = parse_date(c['date'])
        if not d: continue
        asin = c.get('asin')
        out.append({'key': f"{s['k']}:{c['num']}", 'series': s['t'], 'author': (s.get('au') or '').split(';')[0].split(',')[0].strip(),
                    'book': c['num'], 'date': d, 'have': s.get('have'), 'of': s.get('n'), 'genre': s.get('g', ''),
                    'title': html.unescape(html.unescape(c.get('title') or f"{s['t']} {c['num']}")), 'asin': asin,
                    'img': (lambda i: f"https://m.media-amazon.com/images/I/{i}._SY400_.jpg" if i else None)(covers.img(data, asin, c.get('img'), cc)),
                    # nodl=1: Amazon's own apple-app-site-association excludes it, so the link opens
                    # in the browser instead of being handed to the Amazon app
                    'link': f'https://www.amazon.com/dp/{asin}?nodl=1' if asin else 'https://www.amazon.com/s?i=digital-text&nodl=1&k=' + urllib.parse.quote_plus(f"{s['t']} book {c['num']}")})
    return sorted(out, key=lambda r: r['date'])

def render(due, today, mail, preview=False):
    e = html.escape
    day = today.strftime('%A, %B %-d')
    cards = []
    for r in due:
        when = 'Out today' if r['date'] == today else (f"Out {r['date'].strftime('%b %-d')}" if r['date'] > today else f"Released {r['date'].strftime('%b %-d')}")
        cover = (f'<a href="{e(r["link"])}"><img src="{e(r["img"])}" width="120" alt="" style="display:block;width:120px;height:auto;border-radius:4px;box-shadow:0 2px 8px rgba(0,0,0,.18)"></a>' if r['img'] else '')
        meta = ' · '.join(x for x in [e(r['author']), e(r['genre'])] if x)
        cards.append(f'''
<table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="margin:0 0 18px;background:#ffffff;border:1px solid #d5ddd9;border-radius:6px">
  <tr>
    <td width="136" valign="top" style="padding:16px 0 16px 16px">{cover}</td>
    <td valign="top" style="padding:16px 18px 16px 6px;font-family:'Avenir Next','Segoe UI',Helvetica,Arial,sans-serif;color:#16201d">
      <div style="font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#a65f00;margin:2px 0 6px">{e(when)}</div>
      <div style="font-size:19px;font-weight:700;line-height:1.25;margin:0 0 4px"><a href="{e(r["link"])}" style="color:#16201d;text-decoration:none">{e(r["title"])}</a></div>
      <div style="font-size:14px;color:#63706c;margin:0 0 6px">{e(r["series"])} · Book {e(str(r["book"]))} of {e(str(r["of"]))}</div>
      <div style="font-size:13px;color:#63706c;margin:0 0 14px">{meta} · you have {e(str(r["have"]))} of {e(str(r["of"]))}</div>
      <a href="{e(r["link"])}" style="display:inline-block;background:#0e6f66;color:#ffffff;text-decoration:none;font-weight:700;font-size:14px;padding:9px 14px;border-radius:5px">Open on Kindle ↗</a>
    </td>
  </tr>
</table>''')
    banner = '<div style="font-size:12px;color:#a65f00;margin:0 0 10px">Preview — this is what a release-day email looks like.</div>' if preview else ''
    page = f'''<!doctype html><html><body style="margin:0;padding:0;background:#f1f4f2">
<table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="background:#f1f4f2"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="max-width:560px">
  <tr><td style="font-family:'Avenir Next','Segoe UI',Helvetica,Arial,sans-serif;padding:0 4px 14px">
    {banner}
    <div style="font-size:24px;font-weight:700;letter-spacing:-.02em;color:#16201d">New on your shelf</div>
    <div style="font-size:14px;color:#63706c;margin-top:4px">{e(day)} · {len(due)} release{'s' if len(due) != 1 else ''}</div>
  </td></tr>
  <tr><td>{''.join(cards)}</td></tr>
  <tr><td style="font-family:'Avenir Next','Segoe UI',Helvetica,Arial,sans-serif;font-size:12px;color:#63706c;padding:6px 4px 0">
    {open_link(mail, 'color:#0e6f66')}mark a series paused, dropped or hidden there to stop these, or switch these emails off in Settings.
  </td></tr>
</table></td></tr></table></body></html>'''
    text = '\n\n'.join(f"{r['title']}\n{r['series']} · Book {r['book']} of {r['of']} · {r['author']} · you have {r['have']} of {r['of']}\n{r['link']}" for r in due) + (f"\n\nShelf: {mail['link']}" if (mail or {}).get('link') else '') + '\n'
    subject = ('Preview: ' if preview else '') + 'Out today: ' + ', '.join(f"{r['series']} {r['book']}" for r in due[:3]) + (' …' if len(due) > 3 else '')
    return subject, text, page

def send(mail, subject, text, page=None, to=None):
    how, signs_in = mail.get('security') or 'starttls', mail.get('user') and mail.get('password')
    if how == 'none' and signs_in: raise smtplib.SMTPException('A password is not sent without encryption. Set Encryption to starttls or tls in the configuration of the app.')
    msg = EmailMessage()
    msg['Subject'] = ' '.join(subject.split())   # a title can hold a line break, which a subject cannot
    msg['From'] = mail['from']
    msg['To'] = to or mail['to']
    msg.set_content(text)
    if page: msg.add_alternative(page, subtype='html')
    safe = ssl.create_default_context()
    with (smtplib.SMTP_SSL(mail['host'], mail['port'], context=safe, timeout=30) if how == 'tls' else smtplib.SMTP(mail['host'], mail['port'], timeout=30)) as s:
        if how == 'starttls': s.starttls(context=safe)
        if signs_in: s.login(mail['user'], mail['password'])
        s.send_message(msg)

def run(data, dry_run=False, preview=False):
    """preview: the next three as a sample, noting nothing. dry_run: only print."""
    mail = server(data)
    today, notified, pages = datetime.date.today(), db.table(data, 'notified'), db.table(data, 'pages')
    for shelf in marks.ids(data):
        if shelf not in pages: continue
        st = marks.state(data, shelf)['settings']
        to = (st.get('email') or '').strip() if st.get('alerts') else None
        if not to: print(shelf, 'alerts off'); continue
        def due():
            rows = candidates(data, shelf)
            return [r for r in rows if r['date'] >= today][:3] if preview else [r for r in rows if r['date'] <= today and f'{shelf}:{r["key"]}' not in notified]
        rows = due()
        if not rows: print(today, shelf, 'nothing upcoming to preview' if preview else 'nothing due'); continue
        if not dry_run and covers.ensure(data, [r['asin'] for r in rows if not r['img']]): rows = due()
        subject, text, page = render(rows, today, mail, preview=preview)
        if dry_run or not mail:
            print(shelf, '->', to); print(subject); print(text); print('(dry run — nothing sent, nothing recorded)' if dry_run else '(no mail server set — nothing sent)'); continue
        send(mail, subject, text, page, to=to)
        if not preview: db.put(data, 'notified', {f'{shelf}:{r["key"]}': today.isoformat() for r in rows})
        print('sent to', to, ':', subject)
