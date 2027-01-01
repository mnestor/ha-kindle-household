"""The library for an assistant: the protocol, what each tool tells, and the one thing it may change."""
import json, unittest
from unittest import mock
from files import Case, readers
from shelves import db, marks, mcp, physical

from test_physical import hc
from test_web import Web


def call(data, person, name, **args):
    out = mcp.answer(data, person, {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': name, 'arguments': args}})['result']
    return out.get('structuredContent'), out


class Library(Case):
    def setUp(self):
        super().setUp()
        book = lambda a, p, **kw: {'a': a, 'p': p, 't': f'Title {a}', 'st': 'P', 'd': '2026-01-01', **kw}
        road = {'k': 'ROAD', 't': 'The Road', 'au': 'Kim Author', 'n': 5, 'hi': 3, 'st': 'next', 'nextb': {'num': 4}, 'coming': {'num': 5, 'date': 'July 18, 2027'}, 'gaps': [2],
                'books': [book('R1', 1), book('R3', 3, st='R')], 'by': ['ann']}
        sea = {'k': 'hcs-9', 't': 'The Sea', 'au': 'Lee Writer', 'n': 2, 'hi': 1, 'st': 'next', 'nextb': {'num': 2}, 'books': [book('hc-5', 1, ph=1, bd='H')], 'uf': 1}
        alone = {'a': 'X1', 't': 'Alone', 'au': 'Sam Solo', 'st': 'A', 'd': '2026-02-01', 'by': ['ben']}
        ears = {'k': 'EARS', 't': 'Heard', 'au': 'Ava Voice', 'n': 1, 'hi': 1, 'st': 'caught', 'books': [book('E1', 1, bd='A')], 'by': ['ben'], 'audio': 1}
        db.put(self.data, 'pages', {'ann': {'series': [road, sea, ears], 'standalone': [], 'lent': {'series': [], 'standalone': [alone]}}})
        db.put(self.data, 'elsewhere', {'ann': {'series': [], 'standalone': [alone]}})
        marks.change(self.data, 'ann', {'ROAD': readers('ann', stars=4, stop={'b': 3, 'c': '7', 'd': '2026-03-01'})}, themselves=True)
        marks.change(self.data, 'ben', {'X1': readers('ben')}, themselves=True)

    def test_the_handshake_and_the_list_of_tools(self):
        hello = mcp.answer(self.data, 'ann', {'jsonrpc': '2.0', 'id': 0, 'method': 'initialize', 'params': {'protocolVersion': '2025-03-26', 'capabilities': {}}})['result']
        self.assertEqual((hello['protocolVersion'], hello['capabilities']), ('2025-03-26', {'tools': {}}))
        self.assertEqual(mcp.answer(self.data, 'ann', {'jsonrpc': '2.0', 'id': 0, 'method': 'initialize', 'params': {'protocolVersion': '1999-01-01'}})['result']['protocolVersion'], mcp.VERSIONS[0])
        self.assertIsNone(mcp.answer(self.data, 'ann', {'jsonrpc': '2.0', 'method': 'notifications/initialized'}))
        tools = {t['name']: t for t in mcp.answer(self.data, 'ann', {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'})['result']['tools']}
        self.assertEqual(sorted(n for n, t in tools.items() if not t['annotations']['readOnlyHint']), ['add_printed_book', 'remove_printed_book'])
        self.assertEqual(mcp.answer(self.data, 'ann', {'jsonrpc': '2.0', 'id': 3, 'method': 'nothing'})['error']['code'], -32601)
        self.assertEqual(mcp.answer(self.data, 'ann', {'id': 3, 'method': 'ping'})['error']['code'], -32600)

    def test_a_search_finds_by_any_words_of_title_book_or_author(self):
        self.assertEqual([r['id'] for r in call(self.data, 'ann', 'search_library', query='kim road')[0]['rows']], ['ROAD'])
        self.assertEqual([r['id'] for r in call(self.data, 'ann', 'search_library', query='title hc-5')[0]['rows']], ['hcs-9'])
        self.assertEqual(call(self.data, 'ann', 'search_library', query='solo')[0]['rows'][0]['readers'], ['Ben'])
        self.assertTrue(call(self.data, 'ann', 'search_library', query=' ')[1]['isError'])

    def test_a_series_in_full(self):
        r = call(self.data, 'ann', 'get_details', id='ROAD')[0]
        self.assertEqual((r['rating'], r['stopped_at'], r['next_out'], r['announced'], r['missing'], r['readers']), (4, 'book 3, chapter 7', 4, {'number': 5, 'date': 'July 18, 2027'}, [2], ['Ann']))
        self.assertEqual([h['how'] for h in r['held']], ['bought', 'Kindle Unlimited, returned'])
        self.assertEqual(call(self.data, 'ann', 'get_details', id='hcs-9')[0]['held'][0]['how'], 'print')
        self.assertTrue(call(self.data, 'ann', 'get_details', id='nope')[1]['isError'])

    def test_parts_of_the_shelf(self):
        ids = lambda show, **kw: [r['id'] for r in call(self.data, 'ann', 'list_shelf', show=show, **kw)[0]['rows']]
        self.assertEqual(ids('next_out'), ['ROAD']); self.assertEqual(ids('next_out', mine=False), ['ROAD', 'hcs-9'])
        self.assertEqual(ids('unfiled'), ['hcs-9']); self.assertEqual(ids('print', mine=False), ['hcs-9'])
        self.assertEqual(ids('kindle_unlimited', mine=False), ['ROAD', 'X1']); self.assertEqual(ids('rated'), ['ROAD'])
        self.assertEqual(ids('audiobook', mine=False), ['EARS']); self.assertEqual(ids('audiobook'), [])
        self.assertTrue(call(self.data, 'ann', 'list_shelf', show='everything')[1]['isError'])

    def test_printed_books_are_found_added_and_taken_off(self):
        def answered(seconds):   # the app's lookup job, a moment later
            db.write(self.data, 'physical_found', {'at': physical.shown(self.data)['asked'], 'q': 'sea', 'books': [physical.found(hc(5, 'One', series=9, pos=1))]})
        with mock.patch.object(mcp.time, 'sleep', answered):
            found = call(self.data, 'ann', 'find_printed_book', query='the sea')[0]['books']
        self.assertEqual(found, [{'hardcover_id': 5, 'title': 'One', 'author': 'An Author', 'series': 'Series 9', 'number': 1, 'year': '2019', 'already_added': False}])
        self.assertTrue(call(self.data, 'ann', 'add_printed_book', hardcover_id=6)[1]['isError'])
        self.assertEqual(call(self.data, 'ann', 'add_printed_book', hardcover_id=5)[0]['books'][0]['hardcover_id'], 5)
        self.assertEqual([b['hardcover_id'] for b in call(self.data, 'ann', 'list_printed_books')[0]['books']], [5])
        self.assertEqual(call(self.data, 'ann', 'remove_printed_book', hardcover_id=5)[0]['books'], [])

    def test_hardcover_not_answering_is_said(self):
        with mock.patch.object(mcp.time, 'sleep', lambda s: None):
            out = call(self.data, 'ann', 'find_printed_book', query='the sea')[1]
        self.assertTrue(out['isError']); self.assertIn('did not answer', out['content'][0]['text'])


class Integration(Web):
    def mcp(self, body, user='u-ann', key='secret'):
        return self.call('POST', '/mcp', body, {'Authorization': f'Bearer {key}', **({'X-Kindle-User': user} if user else {})}, 1)

    def test_only_the_integration_asks_and_only_for_a_reader(self):
        marks.set_person(self.data, 'ann', user='u-ann')
        hello = {'jsonrpc': '2.0', 'id': 1, 'method': 'ping'}
        self.assertEqual(self.mcp(hello, key='wrong')[0], 401)
        self.assertEqual(self.mcp(hello, user='u-nobody')[0], 403); self.assertEqual(self.mcp(hello, user=None)[0], 403)
        self.assertEqual(self.mcp(hello), (200, {'jsonrpc': '2.0', 'id': 1, 'result': {}}))
        self.assertEqual(self.mcp({'jsonrpc': '2.0', 'method': 'notifications/initialized'})[0], 202)
        self.assertEqual(self.mcp([hello])[0], 400); self.assertEqual(self.mcp(b'not json')[0], 400)
        self.assertEqual(self.call('POST', '/mcp', hello, {'X-Remote-User-Id': 'u-ann'})[0], 404)   # not through the pages


import base64, hashlib, http.client, urllib.parse
from shelves import oauth
from test_standalone import ANN, environment

CLAUDE = {'client_id': 'https://claude.ai/oauth/mcp-oauth-client-metadata', 'redirect_uri': 'https://claude.ai/api/mcp/auth_callback'}
VERIFIER = 'v' * 50
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).rstrip(b'=').decode()


class Standalone(Web):
    """An assistant signs in to the container behind a proxy, the way Claude does."""
    def setUp(self): environment(self); super().setUp(); marks.set_person(self.data, 'ann', user='ann')

    def raw(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection('127.0.0.1', self.ports[0], timeout=5)
        c.request(method, path, body, headers or {}); r = c.getresponse(); text = r.read(); c.close()
        return r.status, dict(r.getheaders()), text

    def authorize(self, **more):
        q = {**CLAUDE, 'response_type': 'code', 'code_challenge': CHALLENGE, 'code_challenge_method': 'S256', 'state': 'xyz', **more}
        return q, '/oauth/authorize?' + urllib.parse.urlencode(q)

    def sign_in(self):
        q, path = self.authorize()
        form = urllib.parse.urlencode({**{k: v for k, v in q.items() if k in ('client_id', 'redirect_uri', 'response_type', 'code_challenge', 'code_challenge_method', 'state')}, 'answer': 'yes'})
        code, head, _ = self.raw('POST', '/oauth/authorize', form, {**ANN, 'Origin': 'https://books.example.com', 'Content-Type': 'application/x-www-form-urlencoded'})
        self.assertEqual(code, 302)
        back = urllib.parse.urlsplit(head['Location']); got = urllib.parse.parse_qs(back.query)
        self.assertEqual((back.netloc, got['state']), ('claude.ai', ['xyz']))
        return got['code'][0]

    def tokens(self, **form):
        code, _, text = self.raw('POST', '/oauth/token', urllib.parse.urlencode(form), {'Content-Type': 'application/x-www-form-urlencoded'})
        return code, json.loads(text)

    def test_without_a_token_it_says_where_to_sign_in(self):
        code, head, _ = self.raw('POST', '/mcp', json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'ping'}))
        self.assertEqual(code, 401); self.assertIn('resource_metadata="https://books.example.com/.well-known/oauth-protected-resource"', head['WWW-Authenticate'])
        self.assertEqual(json.loads(self.raw('GET', '/.well-known/oauth-protected-resource')[2])['authorization_servers'], ['https://books.example.com'])
        meta = json.loads(self.raw('GET', '/.well-known/oauth-authorization-server')[2])
        self.assertEqual((meta['authorization_endpoint'], meta['code_challenge_methods_supported']), ('https://books.example.com/oauth/authorize', ['S256']))

    def test_the_reader_is_asked_behind_the_proxy_and_the_assistant_gets_in(self):
        self.assertEqual(self.raw('GET', self.authorize()[1])[0], 403)   # without the proxy's login
        code, head, page = self.raw('GET', self.authorize()[1], headers=ANN)
        self.assertEqual(code, 200); self.assertIn(b'Let claude.ai in?', page); self.assertIn("form-action 'self' https://claude.ai", head['Content-Security-Policy'])
        code, got = self.tokens(grant_type='authorization_code', code=self.sign_in(), code_verifier=VERIFIER, **CLAUDE)
        self.assertEqual((code, got['token_type']), (200, 'Bearer'))
        hello = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'ping'})
        self.assertEqual(json.loads(self.raw('POST', '/mcp', hello, {'Authorization': f"Bearer {got['access_token']}"})[2]), {'jsonrpc': '2.0', 'id': 1, 'result': {}})
        code, again = self.tokens(grant_type='refresh_token', refresh_token=got['refresh_token'], client_id=CLAUDE['client_id'])
        self.assertEqual(code, 200)
        self.assertEqual(self.tokens(grant_type='refresh_token', refresh_token=got['refresh_token'])[1]['error'], 'invalid_grant')   # once
        self.assertEqual(self.raw('POST', '/mcp', hello, {'Authorization': 'Bearer made-up'})[0], 401)

    def test_a_code_is_good_once_for_whom_it_was_given_with_the_right_verifier(self):
        code = self.sign_in()
        self.assertEqual(self.tokens(grant_type='authorization_code', code=code, code_verifier='w' * 50, **CLAUDE)[1]['error'], 'invalid_grant')
        self.assertEqual(self.tokens(grant_type='authorization_code', code=code, code_verifier=VERIFIER, **CLAUDE)[1]['error'], 'invalid_grant')   # tried once already
        code = self.sign_in()
        self.assertEqual(self.tokens(grant_type='authorization_code', code=code, code_verifier=VERIFIER, client_id='https://evil.example/x', redirect_uri=CLAUDE['redirect_uri'])[1]['error'], 'invalid_grant')

    def test_nothing_is_sent_to_another_site_or_without_pkce(self):
        for more in ({'redirect_uri': 'https://evil.example/cb'}, {'client_id': 'c-unknown'}):
            self.assertEqual(self.raw('GET', self.authorize(**more)[1], headers=ANN)[0], 400, more)
        self.assertEqual(self.raw('GET', self.authorize(code_challenge_method='plain')[1], headers=ANN)[0], 400)
        q, _ = self.authorize()
        form = urllib.parse.urlencode({**q, 'answer': 'yes'})
        self.assertEqual(self.raw('POST', '/oauth/authorize', form, {**ANN, 'Origin': 'https://evil.example', 'Content-Type': 'application/x-www-form-urlencoded'})[0], 403)   # a form on another site
        code, head, _ = self.raw('POST', '/oauth/authorize', urllib.parse.urlencode({**q, 'answer': 'no'}), {**ANN, 'Origin': 'https://books.example.com'})
        self.assertIn('error=access_denied', head['Location'])

    def test_an_assistant_can_register_itself(self):
        code, _, text = self.raw('POST', '/oauth/register', json.dumps({'redirect_uris': ['http://localhost:3334/cb'], 'client_name': 'Desktop'}), {'Content-Type': 'application/json'})
        client = json.loads(text); self.assertEqual(code, 201)
        self.assertEqual(self.raw('GET', self.authorize(client_id=client['client_id'], redirect_uri='http://localhost:3334/cb')[1], headers=ANN)[0], 200)
        self.assertEqual(self.raw('GET', self.authorize(client_id=client['client_id'], redirect_uri='http://localhost:9/other')[1], headers=ANN)[0], 400)
        self.assertEqual(self.raw('POST', '/oauth/register', json.dumps({'redirect_uris': ['http://evil.example/cb']}))[0], 400)



class InHomeAssistant(Web):
    def test_there_is_none_of_this(self):
        self.assertEqual(self.call('GET', '/.well-known/oauth-authorization-server', who={})[0], 403)
        self.assertEqual(self.call('POST', '/mcp', {'jsonrpc': '2.0', 'id': 1, 'method': 'ping'}, who={'Authorization': 'Bearer x'})[0], 403)


class Dates(unittest.TestCase):
    def test_announced_dates_sort_by_the_day_not_the_month_s_name(self):
        days = ['April 1, 2027', 'February 18, 2027', 'January 6, 2027', None, 'March 4, 2027']
        self.assertEqual(sorted(days, key=mcp._day), ['January 6, 2027', 'February 18, 2027', 'March 4, 2027', 'April 1, 2027', None])
