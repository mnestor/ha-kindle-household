"""This repository is public: nothing of a real household belongs in it."""
import re, unittest
from files import ROOT

# One word per line: names, hosts and device IDs of the household it is developed in. Git ignores the file, as even checksums of names are easily guessed.
WORDS = ROOT / 'tests' / 'private-words.txt'
PRODUCTS = {'traefik'}   # a proxy the documentation explains; the name of a host like it is private only with its domain, which is a word too
SKIP = {'.git', '__pycache__', '.venv', 'node_modules'}


class Public(unittest.TestCase):
    def test_no_names_addresses_or_devices_of_a_household(self):
        private = set(WORDS.read_text().split()) - PRODUCTS if WORDS.exists() else set()
        for file in (f for f in ROOT.rglob('*') if f.is_file() and f != WORDS and not SKIP & set(f.relative_to(ROOT).parts)):
            try: text = file.read_text()
            except UnicodeDecodeError: continue
            words = set(re.findall(r'[a-z0-9]+', text.lower()))
            self.assertFalse(words & private, file)
            for address in re.findall(r'[\w.+-]+@[\w-]+\.[a-z][\w.-]+', text): self.assertRegex(address, r'@(example\.com|users\.noreply\.github\.com)$|^you@|@(main|master|v\d)', file)
            self.assertFalse(re.findall(r'\b(?:10\.\d+|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\b', text.replace('172.30.32.2', '')), file)
            self.assertFalse([a for a in re.findall(r'\bA0[A-Z0-9]{18,}\b', text)], file)


if __name__ == '__main__': unittest.main()
