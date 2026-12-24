"""HACS shows the name of the latest release. .github/release.sh makes one for each new version in the integration's manifest."""
import json, re, subprocess, unittest
from files import ROOT

SCRIPT = ROOT / '.github' / 'release.sh'
CHANGES = (ROOT / 'kindle_household' / 'CHANGELOG.md').read_text()
number = lambda v: tuple(int(n) for n in v.split('.'))


class Release(unittest.TestCase):
    def setUp(self):
        self.app = re.search(r'^version: "(.+)"$', (ROOT / 'kindle_household' / 'config.yaml').read_text(), re.M)[1]
        self.integration = json.loads((ROOT / 'custom_components' / 'kindle_household' / 'manifest.json').read_text())['version']

    def test_the_versions_are_ones_the_changelog_describes(self):
        for version in (self.app, self.integration): self.assertIn(f'\n## {version}\n', CHANGES)
        self.assertLessEqual(number(self.integration), number(self.app))

    def test_the_notes_are_that_versions_part_of_the_changelog(self):
        notes = subprocess.run(['bash', SCRIPT, 'notes', '0.5.0'], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        self.assertIn('**Ignored**', notes)
        self.assertNotIn('## ', notes)
        self.assertNotIn('The questions page', notes)


class Image(unittest.TestCase):
    def test_the_standalone_image_is_published_after_the_checks_and_from_main_only(self):
        job = re.search(r'^  publish:\n(.*?)(?=^  \w|\Z)', (ROOT / '.github' / 'workflows' / 'validate.yml').read_text(), re.M | re.S)[1]
        for part in ("github.ref == 'refs/heads/main'", 'needs: [app, integration, hacs, hassfest, image]', 'packages: write', 'linux/amd64,linux/arm64'): self.assertIn(part, job)
        self.assertNotIn('contents: write', job)


if __name__ == '__main__': unittest.main()
