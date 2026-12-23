"""The web session made from a connected account, with Amazon's answer made up."""
import io, json, unittest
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


if __name__ == '__main__': unittest.main()
