"""The web session made from a connected account, with Amazon's answer made up."""
import io, json, unittest, urllib.error
from unittest import mock
from files import Case
from shelves import amazon


class Session(Case):
    def test_it_signs_in_from_the_device_file(self):
        (self.data / 'device.json').write_text('{"refresh_token": "R"}')
        answer = {'response': {'tokens': {'cookies': {'.amazon.com': [{'Name': 'at-main', 'Value': '"V"', 'Path': '/', 'Secure': True}]}}}}
        with mock.patch('urllib.request.urlopen', return_value=io.BytesIO(json.dumps(answer).encode())): s = amazon.Session(self.data)
        self.addCleanup(s._lock.close); self.assertEqual([(c.name, c.value) for c in s.jar], [('at-main', 'V')])

    def test_a_second_account_does_not_wait_for_the_first(self):
        answer = json.dumps({'response': {'tokens': {'cookies': {'.amazon.com': [{'Name': 'at-main', 'Value': 'V'}]}}}}).encode()
        for f in ('device.json', 'device-ben.json'): (self.data / f).write_text('{"refresh_token": "R"}')
        with mock.patch('urllib.request.urlopen', lambda *a, **k: io.BytesIO(answer)):
            for s in (amazon.Session(self.data), amazon.Session(self.data, self.data / 'device-ben.json')): self.addCleanup(s._lock.close)

    def test_without_an_account_or_with_a_refused_one(self):
        with self.assertRaises(amazon.NotSignedIn): amazon.Session(self.data)
        (self.data / 'device.json').write_text('{"refresh_token": "R"}')
        with mock.patch('urllib.request.urlopen', return_value=io.BytesIO(b'{}')), self.assertRaises(amazon.NotSignedIn): amazon.Session(self.data)


    def test_what_passes_is_asked_again_and_anything_else_is_not(self):
        no = lambda code: urllib.error.HTTPError('u', code, 'x', {}, None)
        def ask(*answers, tries=3):
            left = list(answers)
            def one():
                a = left.pop(0)
                if isinstance(a, Exception): raise a
                return a
            with mock.patch.object(amazon.time, 'sleep') as slept:
                try: got = amazon._retry(one, tries, lambda code: code == 503)
                except OSError as e: got = getattr(e, 'code', type(e).__name__)
            return got, slept.call_count
        self.assertEqual(ask('a'), ('a', 0)); self.assertEqual(ask(no(503), TimeoutError(), 'a'), ('a', 2)); self.assertEqual(ask(no(404)), (404, 0))
        self.assertEqual(ask(no(503), no(503), no(503)), (503, 2)); self.assertEqual(ask(urllib.error.URLError('x'), urllib.error.URLError('x'), tries=2), ('URLError', 1))

    def test_a_book_that_was_never_opened_has_no_place(self):
        (self.data / 'device.json').write_text('{}'); app = amazon.Kindle(self.data / 'device.json', None)
        for code, says in ((404, None), (403, 403)):
            with mock.patch.object(amazon, 'signed', return_value={}), mock.patch('urllib.request.urlopen', side_effect=urllib.error.HTTPError('u', code, 'x', {}, None)):
                try: got = app.place('A1')
                except urllib.error.HTTPError as e: got = e.code
            self.assertEqual(got, says)

    def test_a_book_no_longer_in_the_store_has_no_length(self):
        """Its page is gone. That ended the whole run, every morning, when everything was asked about."""
        class Gone:
            def get(self, path): raise urllib.error.HTTPError('u', 404, 'x', {}, None)
        (self.data / 'device.json').write_text('{}')
        self.assertIsNone(amazon.Kindle(self.data / 'device.json', Gone()).length('A1'))
        class Down:
            def get(self, path): raise urllib.error.HTTPError('u', 500, 'x', {}, None)
        with self.assertRaises(urllib.error.HTTPError): amazon.Kindle(self.data / 'device.json', Down()).length('A1')


if __name__ == '__main__': unittest.main()
