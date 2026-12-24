"""The app without Home Assistant: a proxy in front of it signs people in, and the environment has the settings.
TRUSTED_PROXY turns it on. docs/standalone.md says what each setting is for.

Whoever may talk to the pages can say to be anybody, so only the proxy may, and what it says has to be there once.
"""
import ipaddress, os, re, socket, time, urllib.parse
from pathlib import Path

TIME, ADDRESS = r'([01]?\d|2[0-3]):[0-5]\d', r'[^@\s]+@[^@\s]+\.[^@\s]+'
# What Home Assistant has under Configuration, by the same names in small letters: what is allowed, and what to say when it is not.
OPTIONS = {'sync_day': ('monday|tuesday|wednesday|thursday|friday|saturday|sunday', 'a day of the week in English'), 'sync_time': (TIME, 'a time such as 08:00'), 'check_time': (TIME, 'a time such as 06:00'), 'release_mail_time': (TIME, 'a time such as 07:30'),
           'mail_server': (r'\S+', 'the name of a server'), 'mail_port': (r'[1-9]\d{0,4}', 'a number'), 'mail_security': ('none|starttls|tls', 'none, starttls or tls'), 'mail_user': ('.+', 'text'), 'mail_password': ('.+', 'text'),
           'mail_from': (ADDRESS, 'an email address'), 'mail_to': (ADDRESS, 'an email address'), 'hardcover_token': ('.+', 'text')}
SECRET = ('mail_password', 'hardcover_token')
HEADERS = {'USER_HEADER': 'Remote-User', 'NAME_HEADER': 'Remote-Name', 'GROUPS_HEADER': 'Remote-Groups'}
SETTINGS = ('TRUSTED_PROXY', 'PUBLIC_URL', 'ADMIN_GROUPS', 'ADMIN_USERS', *HEADERS, *(n.upper() for n in OPTIONS), *(f'{n.upper()}_FILE' for n in SECRET))
MISSING = '<no value>'   # what a template in Traefik writes for a claim that is not there: one login for everybody without it
REMEMBER = 10   # seconds that the address of a name is kept: a container that starts again can get another one

def on(env=None): return bool((os.environ if env is None else env).get('TRUSTED_PROXY'))

def names(text): return [n.strip() for n in re.split(r'[,|]', text or '') if n.strip()]   # Authentik puts | between groups

def utf8(text): return text.encode('latin-1', 'replace').decode('utf-8', 'replace')   # the server reads headers as latin-1

def _option(env, name):
    file = env.get(f'{name.upper()}_FILE') if name in SECRET else None
    return (Path(file).read_text() if file else env.get(name.upper()) or '').strip()

def options(env=None):
    """As Home Assistant writes them to options.json."""
    env = os.environ if env is None else env
    found = {n: v for n in OPTIONS if (v := _option(env, n))}
    for n in ('sync_day', 'mail_security'):
        if n in found: found[n] = found[n].lower()
    if 'mail_port' in found: found['mail_port'] = int(found['mail_port'])
    return found

def _network(entry):
    """None for a name."""
    try: return ipaddress.ip_network(entry, strict=False)
    except ValueError: return None

def _proxy_wrong(entry):
    network = _network(entry)
    if network: return not network.prefixlen
    return not re.fullmatch(r'(?=.*[a-zA-Z])[\w.-]+', entry)

def wrong(env=None):
    """What has to be put right before it starts, a sentence each. Never the value of a secret."""
    env = os.environ if env is None else env; out = []
    proxies = names(env.get('TRUSTED_PROXY'))
    if not proxies or any(map(_proxy_wrong, proxies)): out.append('TRUSTED_PROXY has to be the name or address of your proxy, or a network with only the proxy in it. It cannot be everybody.')
    if not re.fullmatch(r'https?://[^/\s]+(/\S*)?', env.get('PUBLIC_URL') or ''): out.append('PUBLIC_URL has to be the address you open the shelves at, such as https://books.example.com.')
    if not names(env.get('ADMIN_GROUPS')) and not names(env.get('ADMIN_USERS')): out.append('ADMIN_GROUPS or ADMIN_USERS has to say who may change the settings.')
    for name, usual in HEADERS.items():
        if not re.fullmatch(r'[\w-]+', env.get(name) or usual): out.append(f'{name} has to be the name of a header, such as {usual}.')
    for name, (allowed, what) in OPTIONS.items():
        try: value = _option(env, name)
        except (OSError, UnicodeDecodeError) as e: out.append(f'{name.upper()}_FILE cannot be read: {type(e).__name__}.'); continue
        if value and not re.fullmatch(allowed, value, re.I) or name == 'mail_port' and value.isdigit() and int(value) > 65535: out.append(f'{name.upper()} has to be {what}.')
        if name in SECRET and env.get(name.upper()) and env.get(f'{name.upper()}_FILE'): out.append(f'Set {name.upper()} or {name.upper()}_FILE, not both.')
    return out

def inside():
    """Where the app is found, for the emails."""
    return '' if on() else ' in Home Assistant'

class Unclear(Exception): pass

class Proxy:
    def __init__(self, env=None):
        env = os.environ if env is None else env
        self.proxies = names(env['TRUSTED_PROXY']); self.known = {}
        self.url = env['PUBLIC_URL']; at = urllib.parse.urlsplit(self.url); self.origin = f'{at.scheme}://{at.netloc}'.lower()
        self.headers = [env.get(name) or usual for name, usual in HEADERS.items()]
        self.admins, self.groups = set(names(env.get('ADMIN_USERS'))), set(names(env.get('ADMIN_GROUPS')))

    def _addresses(self, host):
        at, found = self.known.get(host, (0, ()))
        if not at or time.monotonic() - at > REMEMBER:
            try: found = {a[4][0] for a in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)}
            except OSError: found = ()
            self.known[host] = time.monotonic(), found
        return found

    def trusts(self, address):
        return any(ipaddress.ip_address(address) in network if (network := _network(p)) else address in self._addresses(p) for p in self.proxies)

    def allows(self, origin):
        """A browser says which site a change comes from. Another one must not use somebody's login here."""
        return origin is None or origin.lower() == self.origin

    def viewer(self, headers):
        """(id, name, whether they manage the app), or None without a login."""
        said = []
        for name in self.headers:
            values = headers.get_all(name) or ['']
            if len(values) > 1: raise Unclear(f'The proxy sent {name} more than once. It has to replace what a visitor sends.')
            value = utf8(values[0]).strip(); said.append('' if value == MISSING else value)
        id, name, groups = said
        return (id, name or id, id in self.admins or bool(self.groups & set(names(groups)))) if 0 < len(id) <= 200 else None
