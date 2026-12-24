"""What is set under Configuration of the app in Home Assistant, which writes it to DIR/options.json when the app starts. Without
Home Assistant it comes from the environment (standalone.py)."""
import json
from pathlib import Path
from . import standalone

DAYS = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')

def options(data):
    if standalone.on(): return standalone.options()
    file = Path(data) / 'options.json'
    return json.loads(file.read_text()) if file.exists() else {}

def times(data):
    """{job: [weekday or None for every day, hour, minute]}, in the time zone of Home Assistant or the container."""
    kept = options(data)
    at = lambda name, usual: [int(n) for n in (kept.get(name) or usual).split(':')]
    return {'weekly': [DAYS.index(kept.get('sync_day') or 'wednesday'), *at('sync_time', '08:00')], 'keepalive': [None, *at('check_time', '06:00')], 'mail-releases': [None, *at('release_mail_time', '07:30')]}

def mail(data):
    """The mail server as mail_releases.py uses it, or {} while none is entered."""
    kept = options(data)
    text = lambda name: (kept.get(f'mail_{name}') or '').strip()
    if not text('server'): return {}
    return {'host': text('server'), 'port': kept.get('mail_port') or 25, 'security': kept.get('mail_security') or 'starttls', 'from': text('from'), 'to': text('to'), 'user': text('user'), 'password': kept.get('mail_password') or ''}
