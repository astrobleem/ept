"""eptrepo man: every man page of a repository, by name, in <repo>/man."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

EPTREPO = Path(__file__).resolve().parents[1] / 'eptrepo'


class ManTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name) / 'repo'
        (self.repo / 'pool').mkdir(parents=True)

    def page(self, path, text):
        f = self.repo / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
        return f

    def man(self):
        subprocess.run(['sh', str(EPTREPO), 'man', str(self.repo)], check=True, capture_output=True)
        # nothing left behind
        self.assertEqual([p.name for p in self.repo.glob('.man*')], [])
        man = self.repo / 'man'
        return {str(p.relative_to(man)): p.read_text() for p in man.rglob('*') if p.is_file()}

    def test_pages_of_elks_and_packages(self):
        self.page('elks/lib/man1/ls.1', 'ls')
        self.page('pool/w16/lib/man1/w16.1', 'w16')
        self.page('pool/w16/lib/man1/pinball.1', 'pinball')
        self.page('nightly/pool/picomem/lib/man1/picomem.1', 'picomem')
        names = ['ls', 'w16', 'pinball', 'picomem']
        self.assertEqual(self.man(), {p + n: n for n in names for p in ('', '1/')})

    def test_which_page_wins(self):
        self.page('elks/lib/man1/kill.1', 'kill1')
        self.page('elks/lib/man2/kill.2', 'kill2')
        self.page('elks/lib/man8/shutdown.8', 'elks')
        self.page('pool/a/lib/man1/shutdown.1', 'package')
        self.page('pool/a/lib/man8/shutdown.8', 'package')
        self.page('pool/b/lib/man1/b.1', 'release')
        self.page('nightly/pool/b/lib/man1/b.1', 'nightly')
        self.assertEqual(self.man(), {
            'kill': 'kill1', '1/kill': 'kill1', '2/kill': 'kill2',
            'shutdown': 'elks', '8/shutdown': 'elks', '1/shutdown': 'package',
            'b': 'release', '1/b': 'release'})

    def test_left_out(self):
        self.page('pool/a/lib/man1/8.1', 'a section, not a page')
        self.page('pool/a/lib/man1/a.1.Z', 'compressed')
        self.page('pool/a/lib/man1/a.8', 'wrong section')
        self.page('pool/a/bin/a', 'a program')
        secret = self.page('../secret', 'secret')
        os.symlink(secret, self.repo / 'pool/a/lib/man1/link.1')
        self.assertEqual(self.man(), {})

    def test_old_pages_go(self):
        old = self.page('pool/a/lib/man1/a.1', 'a')
        self.page('pool/b/lib/man1/b.1', 'b')
        self.assertIn('a', self.man())
        old.unlink()
        self.assertEqual(self.man(), {'b': 'b', '1/b': 'b'})


if __name__ == '__main__':
    unittest.main()
