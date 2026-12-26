"""Hostile recipes against the build sandbox.

Run with python3 -m unittest discover -s server/tests. These tests start real
sandboxes, so they need Docker and the builder image (EPT_TEST_IMAGE, default
ept-builder: docker build -t ept-builder -f server/Dockerfile .); without them
they are skipped.
"""
import hashlib
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest

IMAGE = os.environ.get('EPT_TEST_IMAGE', 'ept-builder')
SERVER = Path(__file__).resolve().parents[1]


def have_image():
    if not shutil.which('docker'):
        return False
    return subprocess.run(['docker', 'image', 'inspect', IMAGE],
                          capture_output=True).returncode == 0


@unittest.skipUnless(have_image(), 'needs docker and the %s image' % IMAGE)
class SandboxTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.work = self.root / 'work'
        self.repo = self.root / 'repo'
        self.source = self.root / 'source'
        # a toolchain directory as update_elks leaves it
        tc = self.work / 'toolchain' / 'test'
        (tc / 'elks').mkdir(parents=True)
        (tc / 'elks' / 'marker').write_text('elks\n')
        (tc / 'elks' / 'elkscmd').mkdir()     # eptrepo add -e checks it is an ELKS tree
        (tc / 'ia16-elf').mkdir()
        (self.work / 'toolchain' / 'current').write_text('test\n')
        self.source.mkdir()
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Sandbox test')
        (self.source / 'hello.txt').write_text('hello\n')
        self.git('add', '.')
        self.git('commit', '-q', '-m', 'fixture')
        functions = (SERVER / 'build.sh').read_text().split('\ncase "$1" in\n')[0]
        self.functions = self.root / 'functions.sh'
        self.functions.write_text(functions)

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.source), *args], check=True,
                              capture_output=True, text=True)

    def build(self, settings, prelude='', timeout=None):
        """Build recipe 'pkg' with <settings> as a nightly; return the result."""
        recipe = self.root / 'pkg.pkg'
        recipe.write_text('GIT=file://%s\nSTABLE=no\n%s\n' % (shlex.quote(str(self.source)), settings))
        script = '''export EPT_ALLOW_FILE_GIT=1 WORK=%s REPO=%s IMAGE=%s SANDBOX_UID=%d PATH=%s:$PATH
%s
. %s
mkdir -p "$WORK/git" "$WORK/log"
%s
build_recipe %s force
''' % (shlex.quote(str(self.work)), shlex.quote(str(self.repo)), shlex.quote(IMAGE),
       os.getuid(), shlex.quote(str(SERVER)),
       'export BUILD_TIMEOUT=%d' % timeout if timeout else '',
       shlex.quote(str(self.functions)), prelude, shlex.quote(str(recipe)))
        return subprocess.run(['bash'], input=script, capture_output=True, text=True)

    def published(self, path):
        f = self.repo / 'nightly' / 'pool' / 'pkg' / path.lstrip('/')
        return f.read_text() if f.exists() else None

    def log(self):
        return (self.work / 'log' / 'pkg.log').read_text()

    def test_a_plain_build_is_published(self):
        result = self.build('BUILD="cp hello.txt out.txt"\nFILES=out.txt:/lib/pkg/out.txt')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.published('/lib/pkg/out.txt'), 'hello\n')
        self.assertFalse((self.work / 'build' / 'pkg').exists())

    def test_build_runs_unprivileged_and_sees_elks_read_only(self):
        result = self.build(r'''BUILD='{ id -u; cat "$ELKS/marker"; touch "$ELKS/x" 2>/dev/null && echo elks-writable || echo elks-read-only; } > out.txt'
FILES=out.txt:/out.txt''')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.published('/out.txt').split(),
                         [str(os.getuid()), 'elks', 'elks-read-only'])

    def test_no_network(self):
        result = self.build(r'''BUILD='if curl -sS --max-time 10 -o /dev/null https://github.com 2>/dev/null; then echo online; else echo offline; fi > out.txt'
FILES=out.txt:/out.txt''')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.published('/out.txt'), 'offline\n')

    def test_cannot_see_the_builder_or_the_repository(self):
        self.repo.mkdir()
        (self.repo / 'secret').write_text('repo\n')
        result = self.build(r'''BUILD='for p in "%s" "%s" /repo /var/run/docker.sock; do test -e "$p" && echo "sees $p"; done > out.txt; echo done >> out.txt; touch /x 2>/dev/null && echo root-writable >> out.txt; true'
FILES=out.txt:/out.txt''' % (self.work / 'git', self.repo / 'secret'))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.published('/out.txt'), 'done\n')

    def test_cannot_change_the_builders_clone(self):
        # the build owns its copy of the repository, including .git; the
        # builder's clone, where git runs again, stays as it was
        result = self.build(r'''BUILD='git config core.fsmonitor "touch /tmp/pwned" && echo x > out.txt'
FILES=out.txt:/out.txt''')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        config = (self.work / 'git' / 'pkg' / '.git' / 'config').read_text()
        self.assertNotIn('fsmonitor', config)

    def test_symlink_to_a_builder_file_publishes_nothing(self):
        target = self.work / 'git' / 'pkg' / '.git' / 'config'
        result = self.build('BUILD="ln -s %s out.txt"\nFILES=out.txt:/out.txt' % target)
        self.assertIn('build did not produce out.txt', result.stdout)
        self.assertIsNone(self.published('/out.txt'))

    def test_symlinks_in_a_directory_resolve_within_the_package(self):
        result = self.build(r'''BUILD='mkdir -p root/lib root/bin && echo lib > root/lib/real && ln -s /lib/real root/bin/link && ln -s /etc/hostname root/bin/host'
FILES=root:/
SKIP=yes''')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.published('/bin/link'), 'lib\n')
        self.assertIsNone(self.published('/bin/host'))

    def test_set_e_works_in_build(self):
        # under the old builder BUILD ran inside "if", where bash ignores set -e
        result = self.build(r'''BUILD="set -e
false
echo built > out.txt"
FILES=out.txt:/out.txt''')
        self.assertIn('build failed', result.stdout)
        self.assertIsNone(self.published('/out.txt'))

    def test_timeout_stops_the_build(self):
        result = self.build('BUILD="sleep 60; echo x > out.txt"\nFILES=out.txt:/out.txt', timeout=5)
        self.assertIn('stopped after 5 seconds', self.log())
        self.assertIsNone(self.published('/out.txt'))
        names = subprocess.run(['docker', 'ps', '-a', '--format', '{{.Names}}'],
                               capture_output=True, text=True).stdout
        self.assertNotIn('ept-sandbox-pkg-', names)

    def test_output_size_limit(self):
        result = self.build('BUILD="head -c 2000 /dev/zero > out.bin"\nFILES=out.bin:/out.bin',
                            prelude='OUT_LIMIT=1000')
        self.assertIn('more than OUT_LIMIT', result.stdout)
        self.assertIsNone(self.published('/out.bin'))

    # FETCH: curl is replaced by a function that "downloads" given content

    def fake_curl(self, content):
        return '''curl() { local out; while [ $# -gt 0 ]; do [ "$1" = -o ] && out=$2; shift; done; printf %%s %s > "$out"; }''' % shlex.quote(content)

    def test_fetch_puts_the_checked_file_in_place(self):
        sha = hashlib.sha256(b'payload').hexdigest()
        result = self.build('FETCH="https://example.invalid/p.tar %s deps/p.tar"\n'
                            'BUILD="cp deps/p.tar out.txt"\nFILES=out.txt:/out.txt' % sha,
                            prelude=self.fake_curl('payload'))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.published('/out.txt'), 'payload')

    def test_fetch_with_a_wrong_checksum_never_builds(self):
        sha = hashlib.sha256(b'payload').hexdigest()
        result = self.build('FETCH="https://example.invalid/p.tar %s deps/p.tar"\n'
                            'BUILD="cp deps/p.tar out.txt"\nFILES=out.txt:/out.txt' % sha,
                            prelude=self.fake_curl('tampered'))
        self.assertIn('the recipe expects %s' % sha, result.stdout)
        self.assertFalse((self.work / 'fetch' / sha).exists())
        self.assertIsNone(self.published('/out.txt'))

    def test_fetch_rejects_bad_entries(self):
        sha = 'a' * 64
        for fetch, message in [
                ('http://example.invalid/p %s p' % sha, 'only https://'),
                ('https://example.invalid/p %s' % sha, 'triples'),
                ('https://example.invalid/p %s p' % sha[:-1], 'is not a SHA-256'),
                ('https://example.invalid/p %s /etc/p' % sha, 'relative path'),
                ('https://example.invalid/p %s a/../../p' % sha, 'relative path')]:
            result = self.build('FETCH="%s"\nBUILD=true\nFILES=x:/x' % fetch,
                                prelude=self.fake_curl('x'))
            self.assertIn(message, result.stdout, fetch)
            self.assertIsNone(self.published('/x'), fetch)


if __name__ == '__main__':
    unittest.main()
