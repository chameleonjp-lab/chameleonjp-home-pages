from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
import irregular_sync as sync

NEW = 'b' * 40
OLD = 'a' * 40


class Sync(TestCase):
    def test_requires_actual_merge_into_main(self):
        def check(sha=NEW, merged='2026-12-23', branch='main', repo=1507705828):
            def read(url):
                if url == '/git/ref/heads/main':
                    return {'object': {'sha': NEW}}
                self.assertEqual(url, f'/commits/{NEW}/pulls')
                return [{'merge_commit_sha': sha, 'merged_at': merged,
                         'base': {'ref': branch, 'repo': {'id': repo}}}]
            return sync.merged_head(read)
        self.assertEqual(check(), NEW)
        for wrong in (dict(sha=OLD), dict(merged=None), dict(branch='dev'), dict(repo=1)):
            self.assertIsNone(check(**wrong))
        self.assertRaises(ValueError, sync.revision, '../main')

    def test_current_pin_is_noop(self):
        with patch.object(sync, 'merged_head', return_value=NEW), \
             patch.object(sync.irregular, 'manifest', return_value=(NEW, {})), \
             patch.object(sync.subprocess, 'run') as clone:
            sync.update(NEW)
            clone.assert_not_called()

    def test_pins_only_after_validating_archive_and_head(self):
        for fail, latest in ((True, NEW), (False, OLD), (False, NEW)):
            with self.subTest(fail=fail, latest=latest), TemporaryDirectory() as tmp, \
                 patch.object(sync, 'PIN', Path(tmp) / 'pin.json'), \
                 patch.object(sync, 'merged_head', side_effect=[NEW, latest]), \
                 patch.object(sync.irregular, 'manifest', return_value=(OLD, {})), \
                 patch.object(sync.subprocess, 'run'), \
                 patch.object(sync, 'prepare', return_value=b'next'), \
                 patch.object(sync.irregular, 'install', side_effect=ValueError if fail else None):
                sync.PIN.write_bytes(b'previous')
                if fail or latest != NEW:
                    self.assertRaises(ValueError, sync.update, NEW)
                    self.assertEqual(sync.PIN.read_bytes(), b'previous')
                else:
                    sync.update(NEW)
                    self.assertEqual(sync.PIN.read_bytes(), b'next')

    def test_link_and_unexpected_runtime_file_fail_before_read(self):
        for mode, name in [('120000', 'src/main.js'), ('100644', 'src/secret.env')]:
            tree = f'{mode} blob {OLD}\t{name}\0'.encode()
            with patch.object(sync.subprocess, 'check_output', return_value=tree) as git:
                self.assertRaises(ValueError, sync.prepare, NEW, '.')
                git.assert_called_once()


if __name__ == '__main__':
    main()
