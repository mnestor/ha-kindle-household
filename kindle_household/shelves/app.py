"""The app itself: starts the web process, and the jobs when they are due or asked for.

Each job is a process of its own (cli.py), so one that breaks does not take the rest along. They run in lanes, one at a
time in each: `slow` asks Amazon, `quick` makes the pages again and does not wait for a slow one that is only waiting
itself, `connect` has a person in front of it, `lookup` asks Hardcover what a page searched for. A new database is put in place when all of them are idle.
"""
import datetime, json, os, pwd, secrets, signal, socket, subprocess, sys, time, urllib.request
from . import config, db, hardcover, marks, places, progress, standalone, web
from .amazon import log

WEB_USER = 'web'   # made in the Dockerfile; without it, as on somebody's own computer, everything runs as one user
LOOK = 1   # seconds
DOMAIN = 'kindle_household'

def last_time(when, now):
    """The last moment it should have run."""
    weekday, hour, minute = when
    at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    while at > now or weekday is not None and at.weekday() != weekday: at -= datetime.timedelta(days=1)
    return at

class App:
    def __init__(self, data, start=subprocess.Popen, now=datetime.datetime.now):
        self.data, self.start, self.now = data, start, now
        self.running = {}   # lane: (command, process)
        self.tried, self.rebuilt, self.connected = None, None, marks.asked(data, marks.CONNECT)
        self.looked = marks.asked(data, marks.LOOKUP)
        db.write(data, 'mail', config.mail(data))   # the web process sends the test, and may not read the app's options itself
        db.write(data, 'hardcover', {**db.read(data, 'hardcover', {}), 'set': hardcover.sign_in(data)})   # and Settings says whether there is a token
        if standalone.on(): db.write(data, 'options', {**db.read(data, 'options', {}), 'link': os.environ['PUBLIC_URL']})   # for the emails
        self.times, kept = config.times(data), db.read(data, 'schedule', {})
        # By another clock the last moment may be one that never was, and nothing is to be caught up on.
        changed = {job: now().isoformat() for job, when in self.times.items() if job in kept and when != kept.get('times', self.times).get(job)}
        if progress.going(data): progress.failed(data, 'broken')   # nothing survives a restart
        self.full = kept.get('full', '') if progress.ended_once(data) else ''   # the first one starts again
        db.write(data, 'schedule', {**kept, **changed, 'times': self.times})

    def go(self, lane, *command):
        log('start:', *command)
        self.running[lane] = command, self.start([sys.executable, '-m', 'shelves', '--data', str(self.data), *command])

    def finish(self):
        for lane, (command, process) in list(self.running.items()):
            if process.poll() is None: continue
            del self.running[lane]
            if command == ('weekly',) and progress.going(self.data): progress.failed(self.data, 'broken')   # it was killed, or it would have said so
            log('done:', *command, '' if not process.returncode else f'(ended with {process.returncode})')

    def due(self):
        """What the clock says, the longest overdue first. Noted before it runs: a job that kills the app must not do so for ever."""
        kept = db.read(self.data, 'schedule', {}); now = self.now()
        fresh = {job: now.isoformat() for job in self.times if job not in kept}   # nothing to catch up on in a new installation
        if fresh: kept.update(fresh); db.write(self.data, 'schedule', kept)
        late = [(last_time(when, now), job) for job, when in self.times.items() if last_time(when, now) > datetime.datetime.fromisoformat(kept[job])]
        if not late: return None
        job = min(late)[1]; db.write(self.data, 'schedule', {**kept, job: now.isoformat()})
        return job

    def has_account(self):
        """Whether there is a sign-in at all. Whether it works is in accounts.load()."""
        people = marks.ids(self.data)
        return bool(people) and places.app(self.data, people[0], people[0]).exists()

    def slow(self):
        full = marks.asked(self.data, marks.FULL)
        if full != self.full:
            self.full = full; db.write(self.data, 'schedule', {**db.read(self.data, 'schedule', {}), 'full': full})
            return ['weekly']
        done, wanted = db.read(self.data, 'now', {}).get('done', {}), [(what, marks.asked(self.data, name)) for name, what in ((marks.BOOKS, 'books'), (marks.KINDLE, 'marks'), (marks.RETURN, 'return'))]
        if wanted != self.tried and any(at != done.get(what, '') for what, at in wanted):
            self.tried = wanted   # once: a job that breaks must not be started again every second
            return ['now']
        job = self.due()
        return [job] if job and (self.has_account() or job == 'mail-releases') else None

    def step(self):
        self.finish()
        if (db.path(self.data).with_name('upload.db')).exists():
            if not self.running: self.go('slow', 'swap'); self.rebuilt = None
            return   # nothing new until it is in place
        wanted = marks.asked(self.data, marks.CONNECT)
        if 'connect' not in self.running and wanted != self.connected:
            self.connected = wanted
            if json.loads(wanted)['do'] == 'start': self.go('connect', 'connect')
        looked = marks.asked(self.data, marks.LOOKUP)
        if 'lookup' not in self.running and looked != self.looked: self.looked = looked; self.go('lookup', 'lookup')
        slow = self.running.get('slow', [()])[0]
        if 'slow' not in self.running and marks.ids(self.data) and (job := self.slow()): self.go('slow', *job)
        elif 'quick' not in self.running and slow[:1] not in (('weekly',), ('swap',)):   # these write what the pages are made of
            asked = marks.asked(self.data, marks.REBUILD)
            if asked != self.rebuilt: self.rebuilt = asked; self.go('quick', 'rebuild', *(['--asked'] if asked else []))

def prepare(data):
    """The folder the web process may write in; everything next to it is the jobs' own."""
    folder = data / 'marks'; folder.mkdir(parents=True, exist_ok=True)
    try: user = pwd.getpwnam(WEB_USER) if os.geteuid() == 0 else None
    except KeyError: user = None
    if user:
        for path in (folder, *folder.iterdir()): os.chown(path, user.pw_uid, user.pw_gid)
    for file in data.glob('device*.json'): file.chmod(0o600)
    return {'user': user.pw_uid, 'group': user.pw_gid, 'extra_groups': []} if user else {}

def key(data):
    file = data / 'integration.key'
    if not file.exists():
        with os.fdopen(os.open(file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'w') as f: f.write(secrets.token_urlsafe(32))
    return file.read_text()

def announce(secret):
    """Tells Home Assistant about this app, so the integration only has to be confirmed. It can be set up by hand too."""
    token = os.environ.get('SUPERVISOR_TOKEN')
    if not token: return
    body = json.dumps({'service': DOMAIN, 'config': {'host': socket.gethostname(), 'port': web.INTEGRATION_PORT, 'key': secret}}).encode()
    req = urllib.request.Request('http://supervisor/discovery', body, {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=10): log('Home Assistant knows about the integration')
    except OSError as e: log('Home Assistant was not told about the integration:', e)

def web_environment(env, secret):
    """Without what only the jobs need: the web process has no use for a token or a password."""
    return {**{k: v for k, v in env.items() if 'TOKEN' not in k and not k.startswith('MAIL_')}, 'SHELVES_KEY': secret}

def run(data):
    if standalone.on() and (wrong := standalone.wrong()): sys.exit('It cannot start like this:\n' + '\n'.join(f'- {w}' for w in wrong))
    if not standalone.on() and not os.environ.get('SUPERVISOR_TOKEN'): log('No Home Assistant here. To run without it, set TRUSTED_PROXY; until then nobody can open the pages.')
    limits, secret = prepare(data), key(data)
    env = web_environment(os.environ, secret)
    start = lambda: subprocess.Popen([sys.executable, '-m', 'shelves', '--data', str(data), 'serve'], env=env, **limits)
    server, app = start(), App(data)
    def stop(*_): server.terminate(); [p.terminate() for _, p in app.running.values()]; sys.exit(0)
    signal.signal(signal.SIGTERM, stop)
    announce(secret)
    while True:
        app.step()
        if server.poll() is not None: log('the web process stopped; starting it again'); time.sleep(5); server = start()
        time.sleep(LOOK)
