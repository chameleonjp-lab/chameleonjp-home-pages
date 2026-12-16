import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

import catalog
import head_spinner as spinner


class Guard(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.game = self.root / 'head_spinner'
        self.sha = '1' * 40
        self.extra = 'src/extra.js'
        for key in spinner.REQUIRED | {self.extra}:
            path = self.game / key
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(key)
        self.manifest = self.game / 'release.json'
        (self.root / '.nojekyll').touch()
        (self.root / '404.html').write_text('home')
        for key in catalog.LIQUID:
            path = self.root / key
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text('board')
        outside = {key: self.digest(self.root / key) for key in catalog.LIQUID}
        self.enterContext(patch.object(catalog, 'LIQUID', dict(outside)))
        outside['404.html'] = self.digest(self.root / '404.html')
        self.enterContext(patch.object(catalog, 'OUTSIDE', catalog.catalog(outside)))
        self.package()

    def digest(self, path):
        return catalog.sha256(path.read_bytes()).hexdigest()

    def package(self):
        files = {p.relative_to(self.game).as_posix(): self.digest(p)
                 for p in self.game.rglob('*') if p.is_file() and p != self.manifest}
        self.manifest.write_text(json.dumps(dict(commit=self.sha, files=files)))
        self.expected = self.digest(self.manifest)

    def check(self):
        catalog.verify(self.root, self.expected, self.sha)

    def test_consecutive_verified_revisions(self):
        self.check()
        self.sha = '2' * 40
        (self.game / self.extra).unlink()
        self.package()
        self.check()

    def test_reject(self):
        for key in ['.nojekyll', '404.html', *catalog.LIQUID, 'head_spinner/release.json',
                    'head_spinner/src/game.js', 'head_spinner/' + self.extra]:
            path = self.root / key
            old = path.read_bytes()
            with self.subTest(key=key):
                path.write_text('changed')
                self.assertRaises(ValueError, self.check)
                path.unlink()
                self.assertRaises(ValueError, self.check)
                path.write_bytes(old)
        for key in ['head_spinner/more.js', 'extra', '.hidden']:
            path = self.root / key
            path.touch()
            self.assertRaises(ValueError, self.check)
            path.unlink()
            path.symlink_to(self.manifest)
            self.assertRaises(ValueError, self.check)
            path.unlink()
        self.sha = '2' * 40
        self.assertRaises(ValueError, self.check)

    def test_run_identity(self):
        ok = dict(head_sha=self.sha, head_branch='main', head_repository={'id': 1497769097},
                  path='.github/workflows/verify.yml', event='push', conclusion='success')
        with patch.object(spinner, 'main_head', return_value=self.sha), \
                patch.object(spinner, 'verification_runs', return_value=[ok]) as runs:
            self.assertEqual(spinner.verified_head(), self.sha)
            for field, value in [('head_sha', '2'*40), ('head_repository', {'id': 42}),
                                 ('event', 'pull_request'), ('conclusion', 'failure'),
                                 ('path', 'other'), ('head_branch', 'topic')]:
                runs.return_value = [{**ok, field: value}]
                self.assertRaises(ValueError, spinner.verified_head)
            runs.return_value = []
            self.assertRaises(ValueError, spinner.verified_head)


if __name__ == '__main__':
    main()
