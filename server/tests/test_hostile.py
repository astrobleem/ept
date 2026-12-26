"""Hostile input to eptrepo, which runs as root: a package's file names must
not make eptrepo touch files outside the package. Needs only sh."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SERVER = Path(__file__).resolve().parents[1]
EPTREPO = os.environ.get('EPT_TEST_EPTREPO', str(SERVER / 'eptrepo'))   # to check an old one fails


class DropNamesTests(unittest.TestCase):
    """A directory name with a newline once made eptrepo's line-by-line symlink
    list read as a path outside the package, which it then replaced."""

    def test_names_cannot_point_outside_the_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            victim_dir = root / 'outside'
            victim_dir.mkdir()
            (victim_dir / 'victim').symlink_to('/payload')
            pkg = root / 'pkg'
            (pkg / 'bin').mkdir(parents=True)
            (pkg / 'payload').write_text('attacker\n')
            (pkg / 'bin' / 'tool').write_text('tool\n')
            # pkg/"a\n<outside>"/victim: one line of find's output is <outside>/victim
            evil = Path(str(pkg / 'a') + '\n' + str(victim_dir))
            evil.mkdir(parents=True)
            (evil / 'victim').symlink_to('/payload')
            repo = root / 'repo'
            (repo / 'pool').mkdir(parents=True)
            result = subprocess.run([EPTREPO, 'add', '-s', str(repo), 'evil', '1.0',
                                     str(pkg), '/'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((victim_dir / 'victim').is_symlink(), 'a file outside the package changed')
            self.assertEqual(str((victim_dir / 'victim').readlink()), '/payload')
            published = sorted(str(p.relative_to(repo / 'pool' / 'evil'))
                               for p in (repo / 'pool' / 'evil').rglob('*') if p.is_file())
            self.assertEqual(published, ['VERSION', 'bin/tool', 'payload'])


if __name__ == '__main__':
    unittest.main()
