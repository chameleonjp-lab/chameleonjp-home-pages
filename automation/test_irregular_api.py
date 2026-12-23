import base64
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import call, patch
from urllib.error import HTTPError, URLError

import irregular_api as sync

REV = '1' * 40
OLD = '2' * 40


def http(code, **headers):
    return HTTPError('https://api.github.com/', code, 'response', headers, None)


class Api(TestCase):
    def setUp(self):
        for name, patcher in [('token', patch.dict(os.environ, GH_TOKEN='dummy')),
                              ('sleep', patch.object(sync.time, 'sleep')),
                              ('client', patch.object(sync, 'build_opener'))]:
            setattr(self, name, patcher.start())
            self.addCleanup(patcher.stop)
        self.request = self.client.return_value.open

    def test_requires_token_and_refuses_redirects(self):
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(RuntimeError):
            sync.head()
        self.request.assert_not_called()
        self.assertIsNone(sync.NoRedirect().redirect_request())
        self.request.side_effect = http(302)
        self.assertRaises(HTTPError, sync.head)
        self.sleep.assert_not_called()

    def test_retries_limits_and_transient_failures_with_auth(self):
        self.request.side_effect = [http(403, **{'X-RateLimit-Remaining': '0'}),
                                    http(429, **{'Retry-After': '12'}), http(503),
                                    io.BytesIO(json.dumps({'object': {'sha': REV}}).encode())]
        self.assertEqual(sync.head(), REV)
        self.assertEqual(self.sleep.call_args_list, [call(3), call(12), call(27)])
        for entry in self.request.call_args_list:
            req = entry.args[0]
            self.assertEqual(req.full_url, 'https://api.github.com/repos/chameleonjp-lab/irregular/git/ref/heads/main')
            self.assertEqual(req.get_header('Authorization'), 'Bearer dummy')

    def test_permissions_and_long_backoff_fail_closed(self):
        for code in (401, 403, 404, 422, 429):
            self.request.side_effect = http(code, **({'Retry-After': '90'} if code == 429 else {}))
            self.assertRaises(HTTPError, sync.head)
        self.sleep.assert_not_called()

    def test_bounded_retries(self):
        self.request.side_effect = URLError('network down')
        self.assertRaises(URLError, sync.head)
        self.assertEqual(self.request.call_count, 4)

    def test_current_pin_and_merge_gate(self):
        for current, checked, expected in [(REV, None, ''), (OLD, REV, 'merge=' + REV + '\n'), (OLD, None, '')]:
            pin = {'content': base64.b64encode(json.dumps({'commit': current}).encode())}
            with TemporaryDirectory() as tmp, patch.dict(os.environ, GITHUB_OUTPUT=tmp + '/out'), \
                 patch.object(sync, 'head', return_value=REV), patch.object(sync, 'get', return_value=pin), \
                 patch.object(sync, 'merged_head', return_value=checked) as merged:
                out = Path(tmp) / 'out'
                out.touch()
                if current != REV and not checked:
                    self.assertRaises(ValueError, sync.probe)
                else:
                    sync.probe()
                if current == REV:
                    merged.assert_not_called()
                self.assertEqual(out.read_text(), expected)

    def test_confirm_requires_exact_revision_and_live_verification(self):
        def run(sha, conclusion):
            return {'workflow_runs': [{'head_sha': sha, 'event': 'workflow_dispatch', 'head_branch': 'gh-pages',
                                       'id': 12, 'html_url': 'https://github.com/run', 'status': 'completed',
                                       'conclusion': conclusion}]}
        job = {'jobs': [{'name': 'Verify Head Spinner release digest', 'conclusion': 'success'}]}
        with patch.object(sync, 'get', side_effect=[run(OLD, 'success'), run(REV, 'success'), job]):
            sync.confirm(REV)
        self.sleep.assert_called_once_with(10)
        same = {'object': {'sha': REV}}
        for replies in ([run(REV, 'failure')], [run(REV, 'success'), {'jobs': []}, same]):
            with patch.object(sync, 'get', side_effect=replies):
                self.assertRaises(RuntimeError, sync.confirm, REV)

    def test_follow_concurrent_push_only_with_identical_manifest(self):
        def run(sha, event, result):
            return {'workflow_runs': [{'head_sha': sha, 'head_branch': 'gh-pages', 'event': event,
                                       'id': 12, 'html_url': 'https://github.com/run', 'status': 'completed',
                                       'conclusion': result}]}

        replaced = [run(OLD, 'workflow_dispatch', 'success'), {'jobs': []}, {'object': {'sha': REV}}]
        pin = {'sha': '3' * 40}
        verified = {'jobs': [{'name': 'Verify Head Spinner release test', 'conclusion': 'success'}]}
        pushed = run(REV, 'push', 'success')
        for prefix in (replaced, [run(OLD, 'workflow_dispatch', 'cancelled'), {'object': {'sha': REV}}]):
            with patch.object(sync, 'get', side_effect=prefix + [pin, pin, pushed, verified]) as get:
                sync.confirm(OLD)
                self.assertIn('head_sha=' + REV, get.call_args_list[-2].args[1])
        for suffix in ([pin, {'sha': '4' * 40}], [pin, pin, run(REV, 'push', 'failure')]):
            with patch.object(sync, 'get', side_effect=replaced + suffix):
                self.assertRaises(RuntimeError, sync.confirm, OLD)


if __name__ == '__main__':
    main()
