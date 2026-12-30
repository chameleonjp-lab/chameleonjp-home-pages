"""Run against the real candidate and either real fixed packager, without network."""
from contextlib import ExitStack
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
from urllib.error import HTTPError

import spinner_schedule as gate

GAME = '1' * 40
HOME = '2' * 40
MOVED = '3' * 40
REF = 'refs/heads/gh-pages'
DIGEST = 'a' * 64
KEY = gate.receipt_key(GAME, HOME, DIGEST)
JOB = {'name': gate.VERIFY_PREFIX + KEY, 'status': 'completed', 'conclusion': 'success'}
RUN = {'id': 11, 'head_sha': HOME, 'head_branch': 'gh-pages',
       'path': '.github/workflows/pages.yml', 'event': 'push',
       'status': 'completed', 'conclusion': 'success'}
BASE_RUN = {'head_sha': GAME, 'head_branch': 'main',
            'head_repository': {'id': 1497769097},
            'path': '.github/workflows/verify.yml', 'event': 'push',
            'status': 'completed', 'conclusion': 'success'}
PENDING = {**BASE_RUN, 'status': 'in_progress', 'conclusion': None}
ACTUAL_GAME_HEAD = gate.game_head
ACTUAL_LIVE_RECEIPT = gate.live_receipt


class Gate(TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        self.counts = stack.enter_context(patch.object(gate, 'counts_due', return_value=False))
        self.game = stack.enter_context(patch.object(gate, 'game_head', return_value=GAME))
        self.home = stack.enter_context(patch.object(gate, 'home_head', return_value=HOME))
        self.runs = stack.enter_context(patch.object(gate.spinner, 'verification_runs', return_value=[BASE_RUN]))
        self.live_receipt = stack.enter_context(patch.object(gate, 'live_receipt', return_value=None))
        self.live = stack.enter_context(patch.object(gate.spinner, 'live', return_value={'commit': MOVED}))
        self.home_api = stack.enter_context(patch.object(gate, 'home_api', side_effect=AssertionError('unexpected API')))
        self.read = stack.enter_context(patch.object(gate.spinner, 'read', side_effect=AssertionError('unexpected live read')))
        self.package = stack.enter_context(patch.object(gate.spinner, 'package'))
        self.git = stack.enter_context(patch.object(gate.spinner, 'git', side_effect=AssertionError('unexpected git')))
        self.nap = stack.enter_context(patch.object(gate.time, 'sleep'))

    def plan(self, event='workflow_dispatch', **overrides):
        values = dict(event=event, ref=REF, checkout=HOME,
                      wanted_game=GAME, wanted_home=HOME, delays=(0, 1, 2))
        return gate.plan(**(values | overrides))

    def receipts(self, runs, jobs=()):
        self.live_receipt.return_value = DIGEST
        self.home_api.side_effect = [
            {'total_count': len(runs), 'workflow_runs': list(runs)},
            *({'jobs': list(js)} for js in jobs),
        ]

    def test_game_ref_implemented_without_legacy_main_head_api(self):
        self.git.side_effect = None
        self.git.return_value = (GAME + '\trefs/heads/main\n').encode()
        self.assertEqual(ACTUAL_GAME_HEAD(), GAME)
        self.git.assert_called_once_with('ls-remote', '--exit-code', gate.spinner.ORIGIN, 'refs/heads/main')
        self.git.return_value = (GAME + '\trefs/heads/other\n').encode()
        with self.assertRaises(ValueError):
            ACTUAL_GAME_HEAD()

    def test_live_digest_is_raw_bytes_and_404_is_unpublished(self):
        manifest = {'commit': GAME}
        raw = json.dumps(manifest, indent=2).encode() + b'\n'
        self.read.side_effect = None
        self.read.return_value = raw
        self.assertEqual(ACTUAL_LIVE_RECEIPT(GAME), sha256(raw).hexdigest())
        self.assertIsNone(ACTUAL_LIVE_RECEIPT(MOVED))
        self.read.side_effect = HTTPError('fixture', 404, 'Not found', None, None)
        self.assertIsNone(ACTUAL_LIVE_RECEIPT(GAME))
        self.read.side_effect = HTTPError('fixture', 500, 'Error', None, None)
        with self.assertRaises(HTTPError):
            ACTUAL_LIVE_RECEIPT(GAME)

    def test_pending_is_deferred_without_touching_public_manifest(self):
        self.runs.return_value = [PENDING]
        self.assertEqual(self.plan(event='push'), ('pending', GAME, HOME))
        self.assertEqual(self.nap.call_count, 2)
        self.live_receipt.assert_not_called()
        self.package.assert_not_called()

    def test_absent_then_pending_then_exact_success_same_pair(self):
        self.runs.side_effect = [[], [PENDING], [BASE_RUN]]
        self.assertEqual(self.plan(event='push'), ('ready', GAME, HOME))
        self.assertEqual(self.runs.call_count, 3)
        self.live_receipt.assert_called_once_with(GAME)

    def test_watch_defers_immediately_and_later_selects_fixed_pair(self):
        self.runs.side_effect = [[PENDING], [BASE_RUN]]
        self.assertEqual(self.plan(event='watch'), ('pending', GAME, HOME))
        self.live_receipt.assert_not_called()
        self.assertEqual(self.plan(event='watch'), ('ready', GAME, HOME))
        self.nap.assert_not_called()

    def test_schedule_and_notification_retry_latest_then_skip_duplicate(self):
        def watch(event):
            with TemporaryDirectory() as tmp:
                result = Path(tmp) / 'out'
                with patch.dict(os.environ, {'GITHUB_EVENT_NAME': event,
                                             'GITHUB_REF': 'refs/heads/main', 'GITHUB_SHA': HOME,
                                             'GITHUB_OUTPUT': str(result)}, clear=True):
                    gate.command('watch')
                return dict(line.split('=', 1) for line in result.read_text().splitlines())

        for first, retry in [('schedule', 'workflow_dispatch'), ('workflow_dispatch', 'schedule')]:
            with self.subTest(first=first):
                self.game.return_value = GAME
                self.live_receipt.return_value = None
                self.runs.side_effect = [[PENDING], [{**BASE_RUN, 'head_sha': MOVED}],
                                         [{**BASE_RUN, 'head_sha': MOVED}]]
                self.assertEqual(watch(first), dict(ready='false', game=GAME, home=HOME))
                self.game.return_value = MOVED
                self.assertEqual(watch(retry), dict(ready='true', game=MOVED, home=HOME))
                key = gate.receipt_key(MOVED, HOME, DIGEST)
                self.receipts([RUN], [[{**JOB, 'name': gate.VERIFY_PREFIX + key}]])
                self.assertEqual(watch(first), dict(ready='false', game=MOVED, home=HOME))
        self.nap.assert_not_called()
        self.package.assert_not_called()

    def test_same_manifest_without_public_file_verification_is_repairable(self):
        self.receipts([RUN], [[{**JOB, 'conclusion': 'skipped'}]])
        self.assertEqual(self.plan(), ('ready', GAME, HOME))
        self.receipts([{**RUN, 'conclusion': 'failure'}])
        self.assertEqual(self.plan(event='watch'), ('ready', GAME, HOME))

    def test_full_exact_receipt_deduplicates_push_watch_dispatch(self):
        for event in ('push', 'watch', 'workflow_dispatch'):
            with self.subTest(event=event):
                self.receipts([{**RUN, 'event': 'workflow_dispatch'}], [[JOB]])
                self.assertEqual(self.plan(event=event), ('already-verified', GAME, HOME))
        self.package.assert_not_called()

    def test_verified_pair_can_publish_new_counts_without_a_game_change(self):
        self.counts.return_value = True
        for event in ('watch','workflow_dispatch'):
            self.receipts([RUN], [[JOB]])
            self.assertEqual(self.plan(event=event), ('ready', GAME, HOME))
        self.receipts([RUN], [[JOB]])
        self.assertEqual(self.plan(event='push'), ('already-verified', GAME, HOME))
        self.assertEqual(self.counts.call_count, 2)
        self.runs.return_value = [PENDING]
        self.assertEqual(self.plan(event='watch'), ('pending', GAME, HOME))
        self.assertEqual(self.counts.call_count, 2)

    def test_deferred_home_only_push_resumes_even_if_game_remains_live(self):
        self.runs.return_value = [PENDING]
        self.assertEqual(self.plan(event='push'), ('pending', GAME, HOME))
        self.runs.return_value = [BASE_RUN]
        self.receipts([{**RUN, 'head_sha': MOVED}])
        self.assertEqual(self.plan(event='watch'), ('ready', GAME, HOME))
        self.receipts([RUN], [[JOB]])
        self.assertEqual(self.plan(event='watch'), ('already-verified', GAME, HOME))

    def test_wrong_receipt_or_rewritten_manifest_does_not_suppress_recovery(self):
        for job in ({**JOB, 'name': gate.VERIFY_PREFIX + gate.receipt_key(GAME, HOME, 'b' * 64)},
                    {**JOB, 'conclusion': 'failure'}, {**JOB, 'status': 'in_progress'},
                    {**JOB, 'name': 'verify-head-spinner'}):
            with self.subTest(job=job):
                self.receipts([RUN], [[job]])
                self.assertEqual(self.plan(event='watch'), ('ready', GAME, HOME))

    def test_receipt_lookup_is_scoped_to_exact_home_workflow_and_post_verify_job(self):
        self.receipts([RUN], [[JOB]])
        self.assertEqual(self.plan(), ('already-verified', GAME, HOME))
        urls = [a.args[0] for a in self.home_api.call_args_list]
        self.assertIn('head_sha=' + HOME, urls[0])
        self.assertIn('branch=gh-pages', urls[0])
        self.assertEqual(urls[1], 'actions/runs/11/jobs?per_page=30')

    def test_successful_noops_do_not_hide_an_older_exact_receipt(self):
        self.live_receipt.return_value = DIGEST
        noops = [{**RUN, 'id': n, 'event': 'workflow_dispatch'} for n in range(31, 11, -1)]
        first_page = [{'total_count': 21, 'workflow_runs': noops},
                      *({'jobs': [{**JOB, 'conclusion': 'skipped'}]} for _ in noops)]
        self.home_api.side_effect = [*first_page, {'total_count': 21, 'workflow_runs': [RUN]},
                                     {'jobs': [JOB]}]
        self.assertEqual(self.plan(event='watch'), ('already-verified', GAME, HOME))
        self.assertIn('page=2', self.home_api.call_args_list[-2].args[0].split('?')[1].split('&'))
        self.home_api.side_effect = [*first_page, HTTPError('fixture', 503, 'Error', None, None)]
        with self.assertRaises(HTTPError):
            self.plan()

    def test_incomplete_pages_history_is_not_proof_of_an_unpublished_pair(self):
        self.live_receipt.return_value = DIGEST
        for responses in ([{'total_count': 1, 'workflow_runs': []}],
                          [{'total_count': False, 'workflow_runs': []}],
                          [{'total_count': 1, 'workflow_runs': [RUN]}, {'jobs': {}}]):
            with self.subTest(responses=responses):
                self.home_api.side_effect = responses
                with self.assertRaises(ValueError):
                    self.plan(event='watch')

    def test_game_changed_during_ci_wait(self):
        self.runs.return_value = [PENDING]
        self.game.side_effect = [GAME, MOVED]
        self.assertEqual(self.plan(), ('stale', GAME, HOME))
        self.live_receipt.assert_not_called()

    def test_home_changed_even_after_ci_reports_success(self):
        self.home.side_effect = [HOME, MOVED]
        self.assertEqual(self.plan(), ('stale', GAME, HOME))
        self.live_receipt.assert_not_called()

    def test_game_changed_during_manifest_read(self):
        self.game.side_effect = [GAME, GAME, MOVED]
        self.assertEqual(self.plan(), ('stale', GAME, HOME))

    def test_dispatch_commit_differs_from_input(self):
        self.assertEqual(self.plan(checkout=MOVED), ('stale', GAME, HOME))
        self.runs.assert_not_called()
        self.live_receipt.assert_not_called()

    def test_legacy_dispatch_is_a_noop_unless_pinned(self):
        self.assertEqual(self.plan(wanted_game='', wanted_home=''), ('legacy-unpinned', '', ''))
        self.runs.assert_not_called()
        self.live_receipt.assert_not_called()

    def test_untrusted_event_and_partial_pair_rejected(self):
        for overrides in (dict(wanted_home=''), dict(wanted_game='main'),
                          dict(ref='refs/heads/main'), dict(event='pull_request')):
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValueError):
                    self.plan(**overrides)
        self.runs.assert_not_called()

    def test_real_ci_failures_and_identity_mismatches_do_not_fallback(self):
        for override in ({'conclusion': 'failure'}, {'conclusion': 'cancelled'},
                         {'event': 'pull_request'}, {'head_sha': MOVED},
                         {'head_repository': {'id': 42}}, {'head_branch': 'wrong'},
                         {'path': '.github/workflows/unrelated.yml'}, {'status': 'in_progress'}):
            with self.subTest(override=override):
                self.runs.return_value = [{**BASE_RUN, **override}]
                with self.assertRaises(ValueError):
                    self.plan()
        self.live_receipt.assert_not_called()
        self.package.assert_not_called()

    def test_malformed_verification_list_is_not_pending(self):
        for malformed in (None, {}, '', False):
            with self.subTest(malformed=malformed):
                self.runs.return_value = malformed
                with self.assertRaises(ValueError):
                    self.plan()
        self.nap.assert_not_called()
        self.live_receipt.assert_not_called()

    def test_verification_restarted_after_plan_defers_package_but_failure_stops(self):
        self.runs.side_effect = [[BASE_RUN], [PENDING], [{**BASE_RUN, 'conclusion': 'failure'}],
                                 [BASE_RUN]]
        self.assertEqual(self.plan(), ('ready', GAME, HOME))
        with patch.dict(os.environ, {'EXPECTED_GAME_SHA': GAME, 'EXPECTED_HOME_SHA': HOME}, clear=True):
            gate.command('package')
            with self.assertRaisesRegex(ValueError, 'verification did not succeed'):
                gate.command('package')
            self.live.assert_not_called()
            self.package.assert_not_called()
        self.assertEqual(self.plan(event='watch'), ('ready', GAME, HOME))

    def test_package_uses_only_bound_revision(self):
        with patch.dict(os.environ, {'EXPECTED_GAME_SHA': GAME, 'EXPECTED_HOME_SHA': HOME}, clear=True):
            gate.command('package')
        self.package.assert_called_once_with(GAME, {'commit': MOVED})
        self.package.reset_mock()
        self.home.return_value = MOVED
        with patch.dict(os.environ, {'EXPECTED_GAME_SHA': GAME, 'EXPECTED_HOME_SHA': HOME}, clear=True):
            with self.assertRaises(ValueError):
                gate.command('package')
        self.package.assert_not_called()

    def test_check_pair_emits_receipt_only_for_valid_upload(self):
        with TemporaryDirectory() as tmp:
            result = Path(tmp) / 'out'
            with patch.dict(os.environ, {'EXPECTED_GAME_SHA': GAME, 'EXPECTED_HOME_SHA': HOME,
                                         'EXPECTED_MANIFEST_DIGEST': DIGEST,
                                         'GITHUB_OUTPUT': str(result)}, clear=True):
                gate.command('check-pair')
                self.runs.return_value = [PENDING, BASE_RUN]
                gate.command('check-pair')
                self.runs.return_value = [{**BASE_RUN, 'conclusion': 'cancelled'}, BASE_RUN]
                with self.assertRaises(ValueError):
                    gate.command('check-pair')
                self.game.return_value = MOVED
                gate.command('check-pair')
            self.assertEqual(result.read_text(), f'ready=true\nreceipt={KEY}\n' + 'ready=false\nreceipt=\n' * 2)


class LabCounterParity(TestCase):
    def test_published_action_games_keep_their_identity_and_count_only_shape(self):
        from review_candidate import review, SUMMARY
        for target in ('irregular', 'usagi_no_hoshihiroi', 'santa_-flyingdisc', 'korenanda',
                       '100m_hashigo', 'sruatnec', 'bonnoumekkyaku_joyanokane'):
            with self.subTest(target=target):
                fixed = ['head_spinner', 'inu_to_amayadori', 'kubitori_hyakushou']
                def row(name):
                    path = 'santa_flyingdisc' if name == 'santa_-flyingdisc' else name
                    return dict(game_slug=name, game_url='https://chameleonjp.com/' + path + '/')
                base = dict(schema_version=1, generated_at='2026-12-23T05:00:00Z',
                            summary=dict.fromkeys(SUMMARY, 0), games=[row(name) for name in fixed],
                            stats={name:dict(total_play_count=0) for name in fixed},
                            monthly=[dict(game_slug=name, play_count=0) for name in fixed])
                first = deepcopy(base)
                first['generated_at'] = '2026-12-23T06:00:00Z'
                first['games'].append(row(target))
                first['stats'][target] = dict(total_play_count=0)
                live = review(base, first)['candidate']
                # The site keeps the approved catalog, including after a stats-only update.
                self.assertEqual(live['games'], base['games'])
                updated = deepcopy(first)
                updated['generated_at'] = '2026-12-23T07:00:00Z'
                updated['stats'][target]['total_play_count'] = 9
                updated['summary']['total_plays'] = 9
                updated['monthly'].append(dict(game_slug=target, play_count=9))
                self.assertEqual(review(live, updated)['candidate']['stats'][target], dict(total_play_count=9))
                removed = deepcopy(base)
                removed['generated_at'] = updated['generated_at']
                self.assertRaises(ValueError, review, live, removed)
                for case in ('players', 'url', 'missing', 'overflow'):
                    bad = deepcopy(updated)
                    if case == 'players':
                        bad['stats'][target]['player_count'] = 0
                    elif case == 'url':
                        bad['games'][-1]['game_url'] = 'https://chameleonjp.com/other/'
                    elif case == 'missing':
                        bad['monthly'].pop()
                    else:
                        bad['monthly'][-1]['play_count'] = 10
                    with self.subTest(case=case):
                        self.assertRaises(ValueError, review, live, bad)



class PagesBusy(TestCase):
    def test_overlap_rechecks_and_respects_the_time_limit(self):
        import subprocess
        from textwrap import dedent
        path = Path(__file__).resolve().parents[1] / '.github/workflows/head-spinner.yml'
        body = path.read_text().split('          # Read the receiver contract', 1)[0]
        start = body.find('          for attempt in {0..20}; do')
        self.assertNotEqual(start, -1)
        check = dedent(body[start:])
        # Exercise the actual shell loop without fetching, sleeping or deploying.
        fixture = r"""
set -euo pipefail
repo=example
waits=0
gh() {
  [[ "$1" == run && "$2" == list ]] || return 2
  if [[ "$mode" == bad ]]; then echo invalid
  elif (( waits < busy )); then echo 1
  else echo 0
  fi
}
sleep() { [[ "$1" == 15 ]] || exit 2; waits=$((waits+1)); }
"""
        for busy, mode, result in [(0, 'ok', 'ready:0'), (2, 'ok', 'ready:2'),
                                   (20, 'ok', 'ready:20'), (21, 'ok', '::error::'),
                                   (0, 'bad', None)]:
            with self.subTest(busy=busy, mode=mode):
                proc = subprocess.run(['/bin/bash', '-c', fixture + check + '\necho "ready:$waits"'],
                                      env={'busy':str(busy), 'mode':mode, 'PATH':'/nonexistent'},
                                      text=True, capture_output=True, timeout=4)
                if busy > 20 or result is None:
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertNotIn('ready:', proc.stdout)
                else:
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                if result is not None:
                    self.assertIn(result, proc.stdout)

if __name__ == '__main__':
    main(verbosity=2)
