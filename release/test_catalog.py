import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

import catalog
import head_spinner as spinner


class InputPages(TestCase):
    def test_exact_inventory_and_live_content(self):
        import input_pages as pages
        current = {key: v['current'] for key, v in pages.PAGES.items()}
        self.assertEqual(len(current), 4)
        inventory = {**current, 'other': 'unchanged'}
        pages.check_inventory(inventory)
        self.assertEqual(inventory, {**{k: v['previous'] for k, v in pages.PAGES.items()},
                                     'other': 'unchanged'})
        for key in current:
            self.assertRaises(ValueError, pages.check_inventory, {**current, key: inventory[key]})
            self.assertRaises(ValueError, pages.check_inventory, {k: v for k, v in current.items() if k != key})
        def fetch(url):
            return url.encode(), b'text/html'
        urls = {'https://chameleonjp.com/' + k.removesuffix('index.html'): k for k in current}
        pins = {key: {'current': pages.sha256(url.encode()).hexdigest()} for url, key in urls.items()}
        with patch.object(pages, 'PAGES', pins):
            pages.verify_live(fetch, lambda _: None)
            stale = lambda url: (b'old', b'text/html') if url.endswith('/johba/') else fetch(url)
            self.assertRaises(ValueError, pages.verify_live, stale, lambda _: None)


class LadderRelease(TestCase):
    def test_game_inventory_and_digest(self):
        import hashigo
        _, files = hashigo.manifest()
        inventory = {hashigo.PREFIX + k: v for k, v in files.items()}
        mixed = {**inventory, 'other/index.html': 'other'}
        hashigo.check_additions(mixed)
        self.assertEqual(mixed, {'other/index.html': 'other'})
        for key in ('index.html', 'js/main.js', 'assets/home.jpg', 'tests/play-start.cjs'):
            changed = {**inventory, hashigo.PREFIX + key: 'unreviewed'}
            self.assertRaises(ValueError, hashigo.check_additions, changed)
        self.assertRaises(ValueError, hashigo.check_additions, {})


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

    def test_no_change_and_rollback(self):
        first = self.manifest.read_bytes()
        self.check()
        self.check()
        self.sha = '2' * 40
        self.package()
        self.check()
        self.manifest.write_bytes(first)
        self.assertRaises(ValueError, self.check)
        self.expected = self.digest(self.manifest)
        self.assertRaises(ValueError, self.check)
        self.sha = '1' * 40
        self.check()

    def test_ordinary_and_refresh_are_required(self):
        requested = set()
        def serve(url):
            key = url.removeprefix(spinner.SITE)
            requested.add(key)
            return (self.game / (key.split('?')[0] or 'index.html')).read_bytes()
        with patch.object(spinner, 'read', side_effect=serve), patch.object(spinner.time,'time_ns',return_value=1):
            spinner.verify(self.expected)
        for suffix in ('','?verify=1'):
            for key in [*spinner.REQUIRED,self.extra,'release.json','']:
                self.assertIn(key + suffix,requested)
        for broken in ['index.html', '', self.extra, 'release.json']:
            with patch.object(spinner, 'read', side_effect=lambda url: b'old' if url==spinner.SITE+broken else serve(url)), \
                    patch.object(spinner.time, 'sleep'):
                self.assertRaises(ValueError, spinner.verify, self.expected)

    def test_browser_cache_keys_are_verified(self):
        keys = [k for k in spinner.REQUIRED | {self.extra} if k.endswith(('.js', '.css'))]
        urls = {k: k + '?v=' + self.digest(self.game / k) for k in keys}
        html = '<html data-spinner-modules><link href="' + urls['style.css'] + '">'
        imports = {'/head_spinner/' + k: '/head_spinner/' + url
                   for k, url in urls.items() if k.endswith('.js')}
        html += '<script type="importmap">' + json.dumps({'imports': imports}) + '</script>'
        (self.game / 'index.html').write_text(html)
        self.package()
        requested = set()

        def serve(url):
            key = url.removeprefix(spinner.SITE)
            requested.add(key)
            return (self.game / (key.split('?')[0] or 'index.html')).read_bytes()

        with patch.object(spinner, 'read', side_effect=serve):
            self.assertTrue(spinner.verify_view(self.expected, ''))
            self.assertTrue(spinner.verify_view(self.expected, '?verify=2'))
        for url in urls.values():
            self.assertIn(url, requested)
            self.assertIn(url + '&verify=2', requested)
        with patch.object(spinner, 'read', side_effect=lambda url:
                          b'stale' if url == spinner.SITE + urls[self.extra] else serve(url)):
            self.assertFalse(spinner.verify_view(self.expected, ''))

    def test_ranking_fallback_requires_both_digests(self):
        import publish
        from types import SimpleNamespace
        key = 'chameleonjp_lab/ranking.html'
        raw = b'<head></head><main>fixture</main>'
        public = raw.replace(b'</head>', b'<meta name="lab-public-statistics" content="1">\n</head>')
        digest = lambda data: catalog.sha256(data).hexdigest()
        for case in ('original', 'pinned', 'changed', 'unapproved'):
            calls = []

            def request(args, **kwargs):
                calls.append(args[-1])
                if case == 'original':
                    data = public
                elif args[-1] == publish.LAB_RANKING_URL:
                    data = raw if case != 'changed' else raw + b'x'
                else:
                    return SimpleNamespace(returncode=22, stdout=b'404')
                (self.root / key).write_bytes(data)
                return SimpleNamespace(returncode=0, stdout=b'200')

            with patch.object(publish, 'LAB_RANKING_RAW_SHA256', digest(raw)), \
                    patch.object(publish.subprocess, 'run', side_effect=request):
                expected = digest(public if case != 'unapproved' else b'other')
                self.assertEqual(publish.fetch(key, self.root, expected), case in ('original', 'pinned'))
                self.assertEqual(len(calls), 1 if case == 'original' else 2)
                if case == 'pinned':
                    self.assertEqual((self.root / key).read_bytes(), public)

    def test_inventory_records_missing_image_on_older_editions(self):
        import review_spinner as review
        from urllib.error import HTTPError
        from contextlib import redirect_stdout
        from io import StringIO
        def serve(url):
            if 'share.jpg' in url:
                raise HTTPError(url, 404, 'missing', {}, None)
            return b'fixture'
        log = StringIO()
        with patch.object(review, 'read', side_effect=serve), redirect_stdout(log):
            review.context('ordinary', '', {})
        self.assertIn('assets/head-spinner-share.jpg 404', log.getvalue())
        self.assertIn('chameleonjp_lab/play-start.js', log.getvalue())

    def test_image_guard(self):
        image=self.game/'assets/head-spinner-share.jpg'
        image.write_bytes(b'approved')
        digest=self.digest(image)
        def fetch(url):
            if 'release.json' in url:
                return json.dumps(dict(files={'assets/head-spinner-share.jpg':digest})).encode()
            return b'approved'
        with patch('lab_update.IMAGE',digest), patch.object(spinner,'read',side_effect=fetch):
            catalog.require_listable(self.root)
            image.write_bytes(b'old')
            self.assertRaises(ValueError,catalog.require_listable,self.root)

    def test_bootstrap_requires_reviewed_local_image_before_listing(self):
        image = self.game / 'assets/head-spinner-share.jpg'
        image.write_bytes(b'approved')
        with patch('lab_update.IMAGE', self.digest(image)), patch.object(spinner, 'read') as read:
            catalog.require_listable(self.root, listed=False)
            read.assert_not_called()
            read.return_value = b'{"files": {}}'
            self.assertRaises(ValueError, catalog.require_listable, self.root, listed=True)
            image.write_bytes(b'old')
            self.assertRaises(ValueError, catalog.require_listable, self.root, listed=False)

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

    def test_proposed_counts_only(self):
        import review_snapshot as review
        def game(slug):
            return dict(game_slug=slug,game_url='https://chameleonjp.com/'+slug+'/',title=slug,
                        description='',display_order=0,share_text='',is_active=True,release_date=None)
        old=dict(schema_version=1,generated_at='2026-01-01T00:00Z',games=[game('porch_pirate')],
                 stats=dict(porch_pirate=dict(total_play_count=5,player_count=0)), monthly=[],
                 summary=dict(total_plays=5,ranked_players=0,today_plays=0,last_7_plays=0,last_30_plays=0))
        previous=json.dumps(old).encode()
        sha=review.digest(previous)
        outside={review.KEY:sha,'another/game.js':'0'*64}
        new=json.loads(previous)
        new['games'].append(game('head_spinner'))
        new['stats']['head_spinner']={'total_play_count':3}
        new['monthly']=[dict(game_slug='head_spinner',play_count=3)]
        new['summary']['total_plays']=8
        new['generated_at']='2026-01-02T00:00Z'
        candidate=json.dumps(new).encode()
        with patch.object(review,'CURRENT',sha), patch.object(review,'OUTSIDE',catalog.catalog(outside)):
            digest, updated=review.proposed(outside,previous,candidate)
            self.assertEqual(digest,review.digest(candidate))
            self.assertEqual(updated,catalog.catalog({**outside,review.KEY:digest}))
            for case in ['players','name','prior','missing','older','duplicate','other']:
                test=json.loads(candidate)
                if case=='players': test['stats']['head_spinner']['player_count']=0
                if case=='name': test['stats']['head_spinner']['name']='example'
                if case=='prior': test['stats']['porch_pirate']['total_play_count']=4
                if case=='missing': del test['stats']['head_spinner']
                if case=='older': test['generated_at']=old['generated_at']
                if case=='duplicate': test['games'].append(game('head_spinner'))
                if case=='other': test['games'][0]['title']='changed'
                self.assertRaises((AssertionError,ValueError),review.proposed,outside,previous,json.dumps(test).encode())
            self.assertRaises(ValueError,review.proposed,{**outside,'other':'a'},previous,candidate)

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


    def test_canonical_lab_cutover_requires_two_matching_pairs(self):
        import canonical
        key, before, after = b'catalog', b'previous directory', b'new directory'
        published = {canonical.CATALOG: canonical.digest(key), canonical.DIRECTORY: canonical.digest(after)}

        def verify(first, second):
            responses = iter([*first, *second])
            catalog.verify_date_rollout(None, catalog.DATE_TARGET_CATALOG,
                                        catalog.kubitori.COUNT_ONLY_SERVED, lambda url: next(responses))

        with patch.object(catalog, 'PREVIOUS_CANONICAL_INDEX', canonical.digest(before)), \
                patch.dict(canonical.PINS['published'], published):
            for index in (before, after):
                verify((key, index), (key, index))
                self.assertRaises(ValueError, verify, (b'wrong', index), (b'wrong', index))
            self.assertRaises(ValueError, verify, (key, before), (key, after))
            self.assertRaises(ValueError, verify, (key, b'unknown'), (key, b'unknown'))

    def test_first_date_rollout_requires_the_reviewed_game_on_both_sides(self):
        old_pair, new_pair = (b'old catalog', b'old index'), (b'date catalog', b'date index')
        game, stats = self.manifest.read_bytes(), b'public statistics'
        digest = lambda data: catalog.sha256(data).hexdigest()
        with patch.multiple(catalog, DATE_PREVIOUS_CATALOG=digest(old_pair[0]),
                            DATE_PREVIOUS_INDEX=digest(old_pair[1]),
                            DATE_GAME_RECEIPT=digest(game), DATE_PUBLIC_STATS=digest(stats)):
            for plain, refresh, staged, receipt, current_stats, allowed in (
                (old_pair, old_pair, game, game, stats, True),
                (old_pair, old_pair, b'changed', game, stats, False),
                (old_pair, old_pair, game, b'changed', stats, False),
                (old_pair, old_pair, game, game, b'old fallback', False),
                (old_pair, new_pair, game, game, stats, False),
                ((new_pair[0], old_pair[1]), new_pair, game, game, stats, False),
                (new_pair, new_pair, b'later game', b'other game', b'later stats', True),
            ):
                with self.subTest(plain=plain, refresh=refresh, staged=staged, allowed=allowed):
                    self.manifest.write_bytes(staged)
                    requests = []
                    def read(url):
                        requests.append(url)
                        pair = refresh if '?review=' in url else plain
                        clean = url.split('?')[0]
                        if clean == catalog.DATE_LAB + 'lab-catalog.js':
                            return pair[0]
                        if clean == catalog.DATE_LAB:
                            return pair[1]
                        if clean == catalog.DATE_GAME:
                            return receipt
                        if clean == catalog.DATE_LAB + 'public-stats.json':
                            return current_stats
                        self.fail('Unexpected URL: ' + url)
                    args = (self.root, digest(new_pair[0]), digest(new_pair[1]), read)
                    if allowed:
                        catalog.verify_date_rollout(*args)
                    else:
                        self.assertRaises(ValueError, catalog.verify_date_rollout, *args)
                    if plain == refresh == new_pair:
                        self.assertEqual(len(requests), 4)


    def test_count_rollout_only_accepts_the_current_date_and_game_as_predecessor(self):
        digest = lambda data: catalog.sha256(data).hexdigest()
        existing, old_index, new_index = b'date catalog', b'date index', b'count-only index'
        game, stats = self.manifest.read_bytes(), b'public statistics'
        with patch.object(catalog, 'DATE_PUBLIC_STATS', digest(stats)):
            for plain, fresh, receipt, allowed in (
                (old_index, old_index, game, True),
                (old_index, old_index, b'other game', False),
                (old_index, new_index, game, False),
                (b'older', b'older', game, False),
                (new_index, new_index, b'later game', True),
            ):
                with self.subTest(plain=plain, fresh=fresh, allowed=allowed):
                    def read(url):
                        clean = url.split('?')[0]
                        if clean == catalog.DATE_LAB + 'lab-catalog.js':
                            return existing
                        if clean == catalog.DATE_LAB:
                            return fresh if '?review=' in url else plain
                        if clean == catalog.DATE_GAME:
                            return receipt
                        if clean == catalog.DATE_LAB + 'public-stats.json':
                            return stats
                        self.fail('Unexpected URL: ' + url)
                    args = (self.root, digest(existing), digest(new_index), read)
                    kwargs = dict(previous=(digest(existing), digest(old_index)), game_receipt=digest(game))
                    if allowed:
                        catalog.verify_date_rollout(*args, **kwargs)
                    else:
                        with self.assertRaises(ValueError):
                            catalog.verify_date_rollout(*args, **kwargs)

class Listing(TestCase):
    def test_listed_directory_guide_and_launch_fallback(self):
        import lab_update as lab
        from review_snapshot import CURRENT
        from snapshot import include_snapshot
        from tempfile import TemporaryDirectory
        self.assertTrue(lab.LIST_HEAD_SPINNER)
        self.assertEqual(lab.GUIDE_SERVED,lab.GUIDE_AFTER)
        self.assertEqual(lab.CARD.count(b'id="title-head_spinner"'),1)
        self.assertNotIn(b'rank-head_spinner',lab.CARD)
        self.assertIn(b'https://chameleonjp.com/head_spinner/assets/head-spinner-share.jpg',lab.CARD)
        raw=Path(__file__).with_name('lab-listing-stats.json').read_bytes()
        self.assertEqual(lab.digest(raw),CURRENT)
        with TemporaryDirectory() as folder:
            (Path(folder)/'chameleonjp_lab').mkdir()
            include_snapshot(raw,folder)
        doc=json.loads(raw)
        self.assertEqual(set(doc['stats']['head_spinner']),{'total_play_count'})
        self.assertEqual(len([row for row in doc['monthly'] if row['game_slug']=='head_spinner']),1)
        self.assertEqual([row['game_url'] for row in doc['games'] if row['game_slug']=='head_spinner'],
                         ['https://chameleonjp.com/head_spinner/'])

    def test_directory_uses_exact_rendered_input_and_keeps_other_markup(self):
        import lab_update as lab
        before = b'i18n/runtime.js?v=20261128-directory\n' + lab.DIRECTORY_MATCH + b'\n<footer>Totals</footer>'
        after = before.replace(lab.DIRECTORY_MATCH, lab.DIRECTORY_HIDDEN, 1)
        after = after.replace(b'20261128-directory', b'1234567890ab')
        pins = {'directory_before': lab.digest(before), 'files': {
            lab.DIRECTORY: {'served': lab.digest(after)},
            lab.LAB + 'i18n/runtime.js': {'served': '1234567890abcdef' * 4}}}
        with patch.object(lab, 'PINS', pins), patch.object(lab, 'LIST_HEAD_SPINNER', False):
            self.assertEqual(lab.directory_bytes(before), after)
            self.assertRaises(ValueError, lab.directory_bytes, before + b'\n')
            self.assertRaises(ValueError, lab.directory_bytes, b'')
            duplicate = before + b'\n' + lab.DIRECTORY_MATCH
            with patch.dict(pins, directory_before=lab.digest(duplicate)):
                self.assertRaises(ValueError, lab.directory_bytes, duplicate)

    def test_spinner_count_only_removes_one_approved_block(self):
        import lab_update as lab
        before = b'<header>Updated at 11:00 JST</header>\n' + lab.COUNT_WITH_STAMP + b'\n<footer>Footer</footer>'
        after = before.replace(lab.COUNT_WITH_STAMP, lab.COUNT_ONLY_TEXT, 1)
        with patch.object(lab, 'PINS', {'files': {lab.DIRECTORY: {'served': lab.digest(before)}}}), \
                patch.object(lab, 'COUNT_ONLY_SERVED', lab.digest(after)):
            self.assertEqual(lab.spinner_count_only(before), after)
            self.assertIn(b'Updated at 11:00 JST', after)
            self.assertNotIn(b'playsEl.textContent +=', after)
            for invalid in (after, before + lab.COUNT_WITH_STAMP, before + b' '):
                with self.assertRaises(ValueError):
                    lab.spinner_count_only(invalid)
        duplicate = before + lab.COUNT_WITH_STAMP
        with patch.object(lab, 'PINS', {'files': {lab.DIRECTORY: {'served': lab.digest(duplicate)}}}), \
                patch.object(lab, 'COUNT_ONLY_SERVED', lab.digest(after)):
            with self.assertRaises(ValueError):
                lab.spinner_count_only(duplicate)

    def test_guide_keeps_every_other_card_and_accepts_the_future_served_version(self):
        import lab_update as lab
        old = b'<main>' + lab.SLOT + b'<li>other work</li>\n</ul></main>'
        listed = old.replace(lab.SLOT, lab.SLOT + lab.CARD, 1)
        with patch.dict(lab.PINS, guide_before=lab.digest(old)), \
                patch.multiple(lab, GUIDE_AFTER=lab.digest(listed), GUIDE_SERVED=lab.digest(old), LIST_HEAD_SPINNER=False):
            for edition in (old, listed):
                self.assertEqual(lab.guide_for_render(lab.guide_bytes(edition)), old)
            self.assertRaises(ValueError, lab.guide_bytes, old + b'x')
            self.assertRaises(ValueError, lab.guide_for_render, listed.replace(b'other work', b'different work'))




class PreviousBundles(TestCase):
    def test_restoration_requires_reviewed_bytes(self):
        import publish as p
        from lab_update import digest
        for slug in ('inubo', 'sabasaba'):
            index = slug + '/index.html'
            script = slug + '/assets/bundle-v1.js'
            self.assertEqual(p.previous_bundle(index), p.SITE+'/'+slug+'/play.html')
            self.assertEqual(p.previous_bundle(script), p.SITE+'/'+script)
            original = b'<head></head>' + (p.OLD+'/'+slug+'/').encode()
            history = ('<script>history.replaceState(history.state,"","/'+slug+'/"+location.search+location.hash)</script>').encode()
            page = original.replace(p.OLD.encode(), p.SITE.encode()).replace(b'</head>', history+b'</head>')
            self.assertEqual(p.restore_bundle(index, page, digest(original)), original)
            for other in (page + b'x', page.replace(history,b''), page.replace(history,history*2)):
                self.assertIsNone(p.restore_bundle(index, other, digest(original)))
            self.assertEqual(p.restore_bundle(script, b'code', digest(b'code')), b'code')
            self.assertIsNone(p.restore_bundle(script, b'changed', digest(b'code')))
        for path in ('other/index.html', 'inubo/assets/../app.js', 'sabasaba/assets/app.css', 'inubo/assets/..a.js'):
            self.assertIsNone(p.previous_bundle(path))


    def test_dual_origin_recovery_preserves_the_canonical_arm(self):
        import publish as p
        from lab_update import digest
        samples = {
            'inubo/assets/legacy-main-2wGLD250.js': (
                f'let share="{p.OLD}/inubo/",u=origin==="{p.SITE}"'
                f'?"{p.SITE}/chameleonjp_lab/inubo-ranking.html":"{p.OLD}/chameleonjp_lab/inubo-ranking.html",'
                f'result="{p.OLD}/inubo/"'),
            'sabasaba/assets/index-DSc7leux.js': (
                f'let game="{p.OLD}/sabasaba/",link="{p.OLD}/sabasaba/",'
                f'lab=origin==="{p.SITE}"?"{p.SITE}/chameleonjp_lab/":"{p.OLD}/chameleonjp_lab/"'),
        }
        for key, sample in samples.items():
            source = sample.encode()
            current = source.replace((p.OLD + '/').encode(), (p.SITE + '/').encode())
            self.assertEqual(p.restore_bundle(key, current, digest(source)), source)
            self.assertIsNone(p.restore_bundle(key, current + b'x', digest(source)))
            self.assertIsNone(p.restore_bundle('inubo/assets/other.js', current, digest(source)))

    def test_no_legacy_network_request_even_when_every_source_is_unavailable(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from types import SimpleNamespace
        from urllib.parse import urlsplit
        import publish as p
        hosts = set()
        def offline(args, **kwargs):
            url = urlsplit(args[-1])
            self.assertEqual(url.scheme, 'https')
            self.assertIn(url.netloc, {'chameleonjp.com', 'raw.githubusercontent.com'})
            hosts.add(url.netloc)
            return SimpleNamespace(returncode=22, stdout=b'404')
        with TemporaryDirectory() as root, redirect_stdout(StringIO()), patch.object(p.subprocess, 'run', offline):
            for key, expected in p.readlist().items():
                p.fetch(key, Path(root), expected)
        self.assertEqual(hosts, {'chameleonjp.com', 'raw.githubusercontent.com'})

    def test_recover_only_from_canonical_origin_with_exact_hash(self):
        import publish as p
        from lab_update import digest
        from types import SimpleNamespace
        key = 'sabasaba/assets/example.js'
        original = ('let url="' + p.OLD + '/sabasaba/"').encode()
        live = original.replace(p.OLD.encode(), p.SITE.encode())
        for current, success in ((original,True), (live,True), (live+b'x',False)):
            calls = []
            def get(args, **kwargs):
                url = args[-1]
                calls.append(url)
                self.assertEqual(url, p.SITE + '/' + key)
                data = current
                Path(args[args.index('-o') + 1]).write_bytes(data)
                return SimpleNamespace(stdout=b'200', returncode=0)
            with TemporaryDirectory() as root, patch.object(p.subprocess, 'run', get):
                self.assertEqual(p.fetch(key, Path(root), digest(original)), success)
                self.assertEqual(len(calls), 1)
                if success:
                    self.assertEqual((Path(root) / key).read_bytes(), original)


class RunningFarmer(TestCase):
    def test_score_links_keep_metadata_separate_and_lead_to_the_game(self):
        import kubitori_scores as scores
        for key in scores.SAMPLES:
            page = scores.page(key).decode()
            url = scores.BASE + key
            self.assertIn('首獲り百姓', page)
            self.assertNotIn('首取り百姓', page)
            self.assertIn(f'property="og:url" content="{url}.html?v=title1"', page)
            for tag in ('property="og:image"', 'name="twitter:image"'):
                self.assertIn(f'{tag} content="{url}.jpg?v=title1"', page)
            self.assertIn('location.replace("../")', page)
            self.assertNotIn('share.jpg', page)
        self.assertIn('617 m · 回避 37 回', scores.page('617-37').decode())
        self.assertIn('1,000 m · 回避 66 回', scores.page('clear').decode())
        for key in ('../index', '2-1.html', '13/0', '0-0"'):
            self.assertRaises(ValueError, scores.page, key)

    def test_score_assets_require_both_input_and_output_pins(self):
        import kubitori_scores as scores
        self.assertRaises(ValueError, list, scores.cards(b'unverified'))
        self.assertRaises(ValueError, scores.check, {scores.PREFIX + 'clear.jpg': '0' * 64})
        keep = {'other/index.html': 'unrelated'}
        part = {scores.PREFIX + '13-0.jpg': scores.SAMPLES['13-0']}
        with patch.object(scores, 'INVENTORY', catalog.catalog(part)):
            table = {**part, **keep}
            scores.check(table)
            self.assertEqual(table, keep)

    def test_farmer_models_keep_the_title_release_and_reject_stale_modules(self):
        import kubitori as k
        _, before = k.title_manifest()
        rev, after = k.model_manifest()
        self.assertEqual(rev, k.MODEL_REV)
        self.assertEqual(set(before), set(after))
        changed = {key for key in before if before[key] != after[key]}
        self.assertEqual(changed, {'src/models/farmer.mjs', 'src/models/horse.mjs',
                                   'src/render/lighting.mjs'})
        for key in changed:
            pins = {k.PREFIX + name: value for name, value in after.items()}
            pins[k.DIRECTORY] = k.SERVED
            pins[k.PREFIX + key] = before[key]
            self.assertRaises(ValueError, k.check_additions, pins)

    def test_farmer_checkpoint_keeps_models_and_rejects_partial_updates(self):
        import kubitori as k
        _, before = k.model_manifest()
        rev, after = k.camp_manifest()
        self.assertEqual(rev, k.CAMP_REV)
        self.assertEqual(after.keys() - before.keys(), {'src/core/checkpoint.mjs', 'src/i18n/checkpoint.mjs'})
        self.assertEqual({key for key in before if before[key] != after[key]},
                         {'index.html', 'src/app.mjs', 'src/ui/share.mjs', 'styles/language.css'})
        for key in k.CAMP_FILES:
            pins = {k.PREFIX + name: value for name, value in after.items()}
            pins[k.DIRECTORY] = k.SERVED
            if key in before:
                pins[k.PREFIX + key] = before[key]
            else:
                del pins[k.PREFIX + key]
            self.assertRaises(ValueError, k.check_additions, pins)

    def test_farmer_sounds_keep_checkpoint_and_reject_incomplete_banks(self):
        import kubitori as k
        _, before = k.camp_manifest()
        rev, after = k.sound_manifest()
        self.assertEqual(rev, k.SOUND_REV)
        ranks = {f'rank{i}-b' for i in range(14) if i != 5} | {'rank5-c'}
        tracks = ranks | {'advance', 'clash', 'honours', 'finish-b', 'triumph-b'}
        self.assertEqual(after.keys() - before.keys(),
                         {f'assets/audio/{name}.mp3' for name in tracks} | {'src/audio/selection.mjs'})
        self.assertEqual({key for key in before if before[key] != after[key]},
                         {'index.html', 'src/app.mjs', 'src/audio/sound.mjs'})
        for key in k.SOUND_FILES:
            pins = {k.PREFIX + name: value for name, value in after.items()}
            pins[k.DIRECTORY] = k.SERVED
            if key in before:
                pins[k.PREFIX + key] = before[key]
            else:
                del pins[k.PREFIX + key]
            self.assertRaises(ValueError, k.check_additions, pins)

    def test_farmer_warrior_keeps_sound_release_and_refuses_old_modules(self):
        import kubitori as k
        _, before = k.sound_manifest()
        rev, after = k.warrior_manifest()
        self.assertEqual(rev, k.WARRIOR_REV)
        self.assertEqual(before.keys(), after.keys())
        self.assertEqual({key for key in before if before[key] != after[key]},
                         {'index.html', 'src/app.mjs', 'src/render/paint.mjs', 'src/models/warrior.mjs'})
        for key in k.WARRIOR_FILES:
            pins = {k.PREFIX + name: value for name, value in after.items()}
            pins[k.DIRECTORY] = k.SERVED
            pins[k.PREFIX + key] = before[key]
            self.assertRaises(ValueError, k.check_additions, pins)

    def test_farmer_walk_preserves_warrior_and_rejects_partial_updates(self):
        import kubitori as k
        _, before = k.warrior_manifest()
        rev, after = k.walk_manifest()
        self.assertEqual(rev, k.WALK_REV)
        self.assertEqual(before.keys(), after.keys())
        self.assertEqual({key for key in before if before[key] != after[key]},
                         {'index.html', 'src/app.mjs', 'src/render/lighting.mjs', 'src/render/paint.mjs'})
        for key in k.WALK_FILES:
            with self.subTest(key=key):
                pins = {k.PREFIX + name: value for name, value in after.items()}
                pins[k.DIRECTORY] = k.SERVED
                pins[k.PREFIX + key] = before[key]
                self.assertRaises(ValueError, k.check_additions, pins)

    def test_farmer_attack_requires_matching_preview_physics_audio_and_rendering(self):
        import kubitori as k
        _, before = k.walk_manifest()
        rev, after = k.strike_manifest()
        self.assertEqual(rev, k.STRIKE_REV)
        self.assertEqual(before.keys(), after.keys())
        self.assertEqual({key for key in before if before[key] != after[key]},
                         {'index.html', 'src/app.mjs', 'src/audio/sound.mjs', 'src/core/checkpoint.mjs',
                          'src/core/defeat.mjs', 'src/core/front.mjs', 'src/core/sim.mjs',
                          'src/render/paint.mjs', 'src/render/ranges.mjs'})
        for key in k.STRIKE_FILES:
            with self.subTest(key=key):
                pins = {k.PREFIX + name: value for name, value in after.items()}
                pins[k.DIRECTORY] = k.SERVED
                pins[k.PREFIX + key] = before[key]
                self.assertRaises(ValueError, k.check_additions, pins)

    def test_farmer_sortie_rejects_stale_modules_and_missing_additions(self):
        import kubitori as k
        _, before = k.strike_manifest()
        rev, after = k.sortie_manifest()
        self.assertEqual(rev, k.SORTIE_REV)
        self.assertEqual(after.keys() - before.keys(), {'src/core/sortie.mjs', 'src/i18n/sortie.mjs'})
        self.assertEqual({key for key in before if before[key] != after[key]},
                         k.SORTIE_MODULES | {'index.html'})
        self.assertEqual(len(k.SORTIE_MODULES), 13)
        for key in k.SORTIE_FILES:
            with self.subTest(key=key), patch.object(k, 'manifest', k.sortie_manifest):
                pins = {k.PREFIX + name: value for name, value in after.items()}
                pins[k.DIRECTORY] = k.SERVED
                if key in before:
                    pins[k.PREFIX + key] = before[key]
                else:
                    del pins[k.PREFIX + key]
                self.assertRaises(ValueError, k.check_additions, pins)

    def test_farmer_muster_rejects_partial_or_stale_uploads(self):
        import kubitori as k
        _, before = k.sortie_manifest()
        rev, after = k.manifest()
        self.assertEqual(rev, k.MUSTER_REV)
        self.assertEqual(len(after), 89)
        self.assertEqual(after.keys() - before.keys(), {'src/ui/result-footer.mjs'})
        self.assertEqual({p for p in after if after[p] != before.get(p)}, k.MUSTER_FILES.keys())
        self.assertEqual(len(k.MUSTER_FILES), 22)
        self.assertEqual(len(k.MUSTER_VERSIONS), 23)
        self.assertEqual(k.MUSTER_VERSIONS[k.IMAGE], 'title1')
        for key in ('styles/style.css', 'src/app.mjs', 'src/ui/result-footer.mjs'):
            self.assertEqual(k.MUSTER_VERSIONS[key], 'record1')
        for name in ('src/core/frames.mjs', 'src/models/warrior.mjs',
                     'src/render/barrage.mjs', 'src/render/culling.mjs', 'src/render/land.mjs',
                     'src/render/opening.mjs', 'src/render/paint.mjs'):
            self.assertEqual(k.MUSTER_VERSIONS[name], 'field6')
        for name in ('src/ui/share.mjs', 'styles/language.css'):
            self.assertEqual(k.MUSTER_VERSIONS[name], 'field5')
        for key in k.MUSTER_FILES:
            with self.subTest(key=key):
                pins = {k.PREFIX + name: value for name, value in after.items()}
                pins[k.DIRECTORY] = k.SERVED
                if key in before:
                    pins[k.PREFIX + key] = before[key]
                else:
                    del pins[k.PREFIX + key]
                self.assertRaises(ValueError, k.check_additions, pins)

    def test_farmer_muster_probes_versioned_runtime_files(self):
        import kubitori as k
        revision, files = k.manifest()
        bodies = {name: name.encode() for name in files}
        pins = {name: k.digest(data) for name, data in bodies.items()}
        requested = set()
        bad = None

        def serve(url):
            if url == 'https://chameleonjp.com/chameleonjp_lab/':
                return b'lab', b'text/html'
            requested.add(url)
            name = url.removeprefix(k.SITE).partition('?')[0] or 'index.html'
            mime = {'.mjs': b'text/javascript', '.css': b'text/css', '.mp3': b'audio/mpeg',
                    '.html': b'text/html', '.jpg': b'image/jpeg'}.get(Path(name).suffix)
            return (b'old' if url == bad else bodies[name]), mime

        with patch.object(k, 'manifest', return_value=(revision, pins)), \
                patch.object(k, 'SERVED', k.digest(b'lab')), patch.object(k.scores, 'public_checks', return_value=[]):
            k.check_live(serve)
            expected = {k.SITE + key + '?v=' + version for key, version in k.MUSTER_VERSIONS.items()}
            self.assertEqual({url for url in requested if '?' in url}, expected)
            for key in ('src/app.mjs', 'src/ui/result-footer.mjs', 'src/ui/share.mjs',
                        'styles/language.css', 'src/render/paint.mjs', 'styles/style.css'):
                bad = k.SITE + key + '?v=' + k.MUSTER_VERSIONS[key]
                self.assertRaises(ValueError, k.check_live, serve)

    def test_live_game_rejects_partial_rollouts_or_non_js_modules(self):
        import kubitori as k
        files = {'index.html': (b'html', b'text/html'),
                 'src/app.mjs': (b'code', b'text/javascript'),
                 k.IMAGE: (b'card', b'image/jpeg')}
        pins = {name: k.digest(data) for name, (data, _) in files.items()}
        public = {k.SITE + key: pair for key, pair in files.items()}
        public[k.SITE] = files['index.html']
        lab = 'https://chameleonjp.com/chameleonjp_lab/'
        public[lab] = (b'lab', b'text/html')
        with patch.object(k, 'manifest', return_value=('1'*40, pins)), patch.object(k, 'SERVED', k.digest(b'lab')):
            k.check_live(public.__getitem__)
            for url in public:
                old = {**public, url: (b'old', public[url][1])}
                self.assertRaises(ValueError, k.check_live, old.__getitem__)
            public[k.SITE + 'src/app.mjs'] = (b'code', b'text/plain')
            self.assertRaises(ValueError, k.check_live, public.__getitem__)

    def test_allowlist_and_exact_upload(self):
        import kubitori as k
        revision, files = k.manifest()
        for bad in ('../index.html', 'src/../index.html', 'assets/.hidden.jpg',
                    'tests/game.mjs', 'src/file.mjs?url', 'src/game.html', 'assets//img.jpg'):
            self.assertIsNone(k.PATH.fullmatch(bad))
        batch = {k.PREFIX + key: value for key, value in files.items()}
        batch[k.DIRECTORY] = k.SERVED
        batch['other/index.html'] = 'unrelated'
        for key in (k.PREFIX + k.IMAGE, k.PREFIX + 'unexpected.mjs', k.DIRECTORY):
            self.assertRaises(ValueError, k.check_additions, {**batch, key: '0' * 64})
        missing = batch.copy()
        del missing[k.PREFIX + 'src/app.mjs']
        self.assertRaises(ValueError, k.check_additions, missing)
        k.check_additions(batch)
        self.assertEqual(batch, {k.DIRECTORY: k.COUNT_ONLY_SERVED, 'other/index.html': 'unrelated'})

    def test_stage_only_verified_bytes(self):
        import kubitori as k
        directory = b'Before\n' + k.SLOT + b'After\n'
        updated = directory.replace(k.SLOT, k.SLOT + k.ROW)
        html = (f'rel="canonical" href="{k.SITE}" property="og:image" content="{k.SITE}{k.IMAGE}" '
                f'name="twitter:image" content="{k.SITE}{k.IMAGE}"').encode()
        blobs = {'index.html': html, k.IMAGE: b'jpeg'}
        files = {key: k.digest(data) for key, data in blobs.items()}
        with TemporaryDirectory() as folder, patch.object(k, 'manifest', return_value=('1'*40, files)), \
                patch.object(k, 'COUNT_ONLY_SERVED', k.digest(directory)), patch.object(k, 'SERVED', k.digest(updated)):
            root = Path(folder)
            page = root / k.DIRECTORY
            page.parent.mkdir()
            page.write_bytes(directory)
            self.assertRaises(ValueError, k.install, root, lambda url: b'changed')
            self.assertFalse((root / k.PREFIX).exists())
            self.assertEqual(page.read_bytes(), directory)
            k.install(root, lambda url: blobs[url.split('1'*40 + '/')[1]])
            self.assertEqual(page.read_bytes(), updated)
            self.assertEqual((root / k.PREFIX / k.IMAGE).read_bytes(), b'jpeg')
            self.assertRaises(ValueError, k.install, root, lambda url: b'changed')

    def test_live_directory_must_be_consistent(self):
        import kubitori as k
        new = b'with thumbnail'
        prior = b'prior page'
        def check(pages):
            def read(url):
                return b'catalog' if 'lab-catalog.js' in url else next(pages)
            catalog.verify_date_rollout(None, k.digest(b'catalog'), k.digest(prior), read)
        with patch.object(k, 'SERVED', k.digest(new)), patch.object(k, 'COUNT_ONLY_SERVED', k.digest(prior)):
            check(iter([new, new]))
            self.assertRaises(ValueError, check, iter([new, prior]))
            self.assertRaises(ValueError, check, iter([new, new + b' ']))


class RunningFarmerCard(TestCase):
    def test_title_correction_is_exact_and_reversible(self):
        import kubitori_card as card
        import lab_update as lab
        k = card.kubitori
        old = b'<title>Lab</title>' + lab.SLOT + lab.CARD + b'other works'
        with patch.object(card, 'GUIDE_SERVED', lab.digest(old)), patch.object(lab, 'GUIDE_AFTER', lab.digest(old)):
            guide = card.guide(old)
            updated = card.title_edit(card.GUIDE, guide)
            self.assertEqual(lab.guide_bytes(updated), old)
            self.assertEqual(card.title_edit(card.GUIDE, updated, reverse=True), guide)
            self.assertRaises(ValueError, card.title_edit, card.GUIDE, updated)
            self.assertIn('首獲り百姓'.encode(), updated)
            self.assertIn(b'share.jpg?v=title1', updated)
            self.assertNotIn('首取り百姓'.encode(), updated)
        directory = k.ROW + card.WORDS + '"title": "首取り百姓" "#首取り百姓"'.encode()
        corrected = card.title_edit(card.DIRECTORY, directory)
        self.assertIn('"#首獲り百姓"'.encode(), corrected)
        self.assertEqual(card.title_edit(card.DIRECTORY, corrected, reverse=True), directory)
        self.assertRaises(ValueError, card.title_edit, card.DIRECTORY, directory + k.ROW)

    def test_public_farmer_probe_is_read_only_and_checks_cors(self):
        import kubitori_counts as counts
        page = b'const SUPABASE_PUBLISHABLE_KEY = "sb_publishable_fixture"'
        body = b'[{"total_play_count":37,"player_count":0}]'
        with patch.object(counts, 'FRESH', counts.digest(page)), patch('subprocess.check_output') as fetch, \
                patch('builtins.print') as log:
            fetch.return_value = b'HTTP/2 200\r\naccess-control-allow-origin: *\r\n\r\n' + body
            counts.probe_public_count(page)
            request = fetch.call_args.args[0]
            self.assertTrue(request[-1].endswith('/rpc/get_game_play_stats'))
            self.assertEqual(json.loads(request[-2]), {'p_game_slug': 'kubitori_hyakushou'})
            log.assert_called_once_with('Verified Running Farmer public count API:', 37, 'plays')
            fetch.return_value = b'HTTP/2 200\r\n\r\n' + body
            counts.probe_public_count(page)
            self.assertTrue(log.call_args.args[0].startswith('::warning::'))

    def test_detail_count_requires_approved_directory_and_preserves_batching(self):
        import story_hidden as hidden
        import kubitori_counts as counts
        self.assertRaises(ValueError, counts.fresh_directory, b'unexpected directory')
        pins = {**hidden.PUBLIC, counts.SENDER: counts.BATCHED}
        self.assertRaises(ValueError, counts.check_fresh, pins.copy())
        fresh = {**pins, hidden.DIRECTORY: counts.FRESH}
        counts.check_fresh(fresh)
        self.assertEqual(fresh, pins)
        hidden.check(fresh)
        counts.check(fresh)
        self.assertEqual(fresh[counts.SENDER], counts.PINS[counts.SENDER]['served'])

    def test_unlisted_story_keeps_the_other_cards_and_counter(self):
        import story_hidden as hidden
        import kubitori_counts as counts
        self.assertEqual(hidden.PUBLIC[hidden.GUIDE], counts.PINS[hidden.GUIDE]['before'])
        pins = {**hidden.PUBLIC, counts.SENDER: counts.BATCHED}
        for key in hidden.PUBLIC:
            self.assertRaises(ValueError, hidden.check, {**pins, key: hidden.BEFORE[key]})
        hidden.check(pins)
        counts.check(pins)
        self.assertEqual(pins[counts.SENDER], counts.PINS[counts.SENDER]['served'])
        self.assertEqual(pins[hidden.DIRECTORY], counts.LISTED)

    def test_batch_sender_and_card_are_one_release(self):
        import kubitori_counts as counts
        self.assertRaises(ValueError, counts.sender, b'unapproved sender')
        self.assertRaises(ValueError, counts.with_count, b'unapproved directory')
        pins = {counts.SENDER: counts.BATCHED, counts.DIRECTORY: counts.COUNTED}
        for key in pins:
            self.assertRaises(ValueError, counts.check, {**pins, key: 'old'})
        counts.check(pins)
        self.assertEqual(pins[counts.SENDER], counts.PINS[counts.SENDER]['served'])
        self.assertEqual(pins[counts.DIRECTORY], counts.LISTED)
        self.assertIn('src/core/starts.mjs', catalog.kubitori.manifest()[1])

    def test_guide_round_trip_only_accepts_exact_addition(self):
        import kubitori_card as card
        import lab_update as lab
        old = b'<title>Lab</title>' + lab.SLOT + lab.CARD + b'other works'
        with patch.object(card, 'GUIDE_SERVED', lab.digest(old)), patch.object(lab, 'GUIDE_AFTER', lab.digest(old)):
            new = card.guide(old)
            self.assertEqual(lab.guide_bytes(new), old)
            self.assertEqual(new.count(card.ENTRY), 1)
            self.assertEqual(new.count(card.WORDS), 1)
            self.assertIn(card.ENTRY + lab.CARD, new)
            self.assertIn((card.kubitori.SITE + card.kubitori.IMAGE).encode(), card.ENTRY)
            self.assertEqual([len(row) for row in card.ROWS], [15, 15])
            for wrong in (new + b' ', new + card.ENTRY, new.replace(card.WORDS, b''),
                          new.replace(card.ENTRY, b'') + card.ENTRY, new.replace(lab.CARD, b'')):
                self.assertRaises(ValueError, lab.guide_bytes, wrong)
            self.assertRaises(ValueError, card.guide, new)

    def test_reject_unapproved_listing_and_mixed_rollout(self):
        import kubitori_card as card
        k = card.kubitori
        self.assertRaises(ValueError, card.directory, b'wrong input')
        def read_pair(a, b):
            pages = iter([a, b])
            def read(url):
                return b'catalog' if 'lab-catalog.js' in url else next(pages)
            catalog.verify_date_rollout(None, k.digest(b'catalog'), k.COUNT_ONLY_SERVED, read)
        with patch.object(card, 'LISTED', k.digest(b'listed')):
            read_pair(b'listed', b'listed')
            self.assertRaises(ValueError, read_pair, b'listed', b'prior')

    def test_public_listing_and_guide_are_both_required(self):
        import kubitori_card as card
        k = card.kubitori
        old = b'<title>Lab</title>' + card.SLOT + card.CARD
        with patch.object(card, 'GUIDE_SERVED', k.digest(old)), patch.object(card, 'LISTED', k.digest(b'listed')), \
                patch.object(k, 'manifest', return_value=('1'*40, {'index.html': k.digest(b'game')})):
            public = {catalog.DATE_LAB: b'listed', catalog.DATE_LAB+'games.html': card.guide(old),
                      k.SITE: b'game', k.SITE+'index.html': b'game'}
            def fetch(url):
                return public[url], b'text/html'
            k.check_live(fetch, listed=True)
            for url in (catalog.DATE_LAB, catalog.DATE_LAB+'games.html'):
                with patch.dict(public, {url: b'previous'}):
                    self.assertRaises(ValueError, k.check_live, fetch, listed=True)


class StoryRelease(TestCase):
    def test_approved_manifest_and_exact_scope(self):
        import amayadori as story
        rev, files = story.manifest()
        inventory = {story.PREFIX + k: v for k, v in files.items()}
        inventory['other/a'] = 'unchanged'
        for bad in ({'index.html': 'changed'}, {'sample22.html': 'extra'}):
            invalid = {**inventory, **{story.PREFIX + k: v for k, v in bad.items()}}
            self.assertRaises(ValueError, story.check_additions, invalid)
        story.check_additions(inventory)
        self.assertEqual(inventory, {'other/a': 'unchanged'})

    def test_archive_is_verified_before_writing(self):
        from io import BytesIO
        from zipfile import ZipFile
        import amayadori as story
        rev = 'a' * 40
        base = story.NAME + '-' + rev + '/dist/'
        html = ('rel="canonical" href="{0}" property="og:url" content="{0}" '
                'property="og:image" content="{0}art/share.jpg" '
                'name="twitter:image" content="{0}art/share.jpg" class="warm"').format(story.SITE).encode()
        def archive(rows):
            buf = BytesIO()
            with ZipFile(buf, 'w') as f:
                f.writestr('other/docs/private.txt', b'never published')
                for k, body in rows.items():
                    f.writestr(base + k, body)
            return buf.getvalue()
        approved = {'index.html': html}
        files = {k: story.digest(v) for k, v in approved.items()}
        self.assertEqual(story.verified_files(archive(approved), rev, files), approved)
        for bad in ({}, {'index.html': html+b'x'}, {**approved, '../index.html': b'x'},
                    {**approved, 'verify22.html': b'no'}):
            self.assertRaises(ValueError, story.verified_files, archive(bad), rev, files)


class StoryListing(TestCase):
    def test_exact_list_scope_and_anchors(self):
        import amayadori_lab as card
        import kubitori_card as prior
        files = card.manifest()
        self.assertEqual(files[card.DIRECTORY]['before'], prior.LISTED)
        self.assertEqual(files[card.CATALOG]['before'], catalog.DATE_TARGET_CATALOG)
        inventory = {k: m['served'] for k, m in files.items()}
        self.assertRaises(ValueError, card.check_additions, {**inventory, card.GUIDE: 'wrong'})
        card.check_additions(inventory)
        self.assertEqual(inventory, {k: m['before'] for k, m in files.items()})
        example = dict(before=card.digest(b'old'), served=card.digest(b'new'), edits=[['old', 'new']])
        self.assertEqual(card.render(b'old', example), b'new')
        self.assertRaises(ValueError, card.render, b'old ', example)
        self.assertRaises(ValueError, card.unlisted_guide, b'id="title-inu_to_amayadori"')
        self.assertRaises(ValueError, card.render, b'old', {**example, 'served': 'other'})

    def test_only_the_exact_public_pair_can_repeat(self):
        from unittest.mock import patch
        import amayadori_lab as card
        import kubitori
        key, idx = b'updated catalog', b'updated directory'
        pair = tuple(card.digest(value) for value in (key, idx))
        def verify(data):
            it = iter(data)
            catalog.verify_date_rollout(None, catalog.DATE_TARGET_CATALOG,
                                        kubitori.COUNT_ONLY_SERVED, lambda url: next(it))
        with patch.object(card, 'pair', return_value=pair):
            verify([key, idx, key, idx])
            self.assertRaises(ValueError, verify, [key, idx, key, idx+b' '])
            self.assertRaises(ValueError, verify, [key+b'x', idx, key, idx])



class UsagiRelease(TestCase):
    def test_plain_count_anchors_exactly_reversible(self):
        import usagi_lab as u
        sample = b'\n'.join(a.encode() for a, _ in u.PLAY_COUNT_DISPLAY_EDITS)
        current = u.play_count_display(sample)
        self.assertEqual(u.play_count_display(current, reverse=True), sample)
        self.assertIn('プレー回数'.encode(), current)
        for wording in ('実験場集計（累計）','作品速報（累計）','aggregate-time','displayFarmerAggregate'):
            self.assertNotIn(wording.encode(), current)
        self.assertIn(b'liveCounters.has(game.slug)', current)
        for bad in (sample+sample, sample.replace(b'lastPublishedSummary = snapshot;', b'lastPublishedSummary = unknown;')):
            self.assertRaises(ValueError, u.play_count_display, bad)

    def test_only_matching_previous_or_current_usagi_pair_may_repeat(self):
        from hashlib import sha256
        import usagi_lab as u
        import kubitori
        import story_hidden
        import irregular_lab as i
        key, prev, new = b'approved catalog', b'previous directory', b'current directory'
        horror = b'Irregular directory'
        h = lambda value: sha256(value).hexdigest()
        def verify(data):
            it = iter(data)
            catalog.verify_date_rollout(None, catalog.DATE_TARGET_CATALOG,
                                        kubitori.COUNT_ONLY_SERVED, lambda url: next(it))
        with patch.dict(story_hidden.PUBLIC, {story_hidden.CATALOG: h(key)}), \
             patch.object(u, 'INDEX_HASH_PREVIOUS', h(prev)), patch.object(u, 'INDEX_HASH', h(new)):
            verify([key, prev, key, prev])
            verify([key, new, key, new])
            older = b'Irregular before error throttling'
            with patch.multiple(i, INDEX_HASH=h(horror), INDEX_HASH_PREVIOUS=h(older)):
                verify([key, older, key, older])
                verify([key, horror, key, horror])
                self.assertRaises(ValueError, verify, [key, older, key, horror])
                self.assertRaises(ValueError, verify, [key, new, key, horror])
            for data in ([key, prev, key, new], [key, new, key, prev], [key, new, key+b'x', new]):
                self.assertRaises(ValueError, verify, data)

    def test_public_read_never_follows_redirect(self):
        from email.message import Message
        from io import BytesIO
        from urllib.error import HTTPError
        from urllib.request import HTTPSHandler, build_opener
        from urllib.response import addinfourl
        import head_spinner as h
        canonical='https://chameleonjp.com/head_spinner/release.json'
        fixture_redirect='https://chameleonjp-lab.github.io/example/release.json'
        class FixtureHTTPS(HTTPSHandler):
            def __init__(self,redirect):
                super().__init__(); self.redirect=redirect; self.hits=[]
            def https_open(self, request):
                url=request.full_url; self.hits.append(url)
                headers=Message()
                status=302 if self.redirect and url==canonical else 200
                if status==302:headers['Location']=fixture_redirect
                response=addinfourl(BytesIO(b'fixture'),headers,url,status)
                response.msg='Found' if status==302 else 'OK'
                return response
        for redirect in (True,False):
            fixture=FixtureHTTPS(redirect)
            # Actual urllib redirect handling, with no network.
            with patch.object(h,'urlopen',build_opener(fixture).open,create=True), \
                 patch.object(h,'build_opener',side_effect=lambda *handlers: build_opener(*handlers,fixture)):
                if redirect:
                    self.assertRaises(HTTPError,h.read,canonical)
                else:
                    self.assertEqual(h.read(canonical),b'fixture')
            self.assertEqual(fixture.hits,[canonical])

    def test_lab_guide_round_trip_and_tampering(self):
        import usagi_lab as u
        import lab_update as lab
        import kubitori_card as farmer
        old = b'<title>Lab</title>' + lab.SLOT + lab.CARD + b'other works'
        with patch.object(farmer, 'GUIDE_SERVED', lab.digest(old)), patch.object(lab, 'GUIDE_AFTER', lab.digest(old)):
            prior = farmer.guide(old)
            guide = farmer.title_edit(lab.GUIDE, prior)
            with patch.dict(u.story_hidden.PUBLIC, {lab.GUIDE: lab.digest(prior)}):
                new = u.rewrite(lab.GUIDE, guide)
                self.assertEqual(lab.guide_bytes(new), old)
                self.assertEqual(new.count(b'id="title-usagi_no_hoshihiroi"'), 1)
                self.assertRaises(ValueError, lab.guide_bytes, new.replace(b'share.jpg"', b'wrong.jpg"'))
                self.assertRaises(ValueError, lab.guide_bytes, new + u.ENTRY.encode())
        self.assertEqual(len(u.TITLES), 15)
        self.assertEqual(len(u.DESCRIPTIONS), 15)


    def test_inventory(self):
        import usagi
        _, files = usagi.manifest()
        self.assertEqual(sum(k.startswith('assets/art/') for k in files), 88)
        self.assertEqual(sum(k.startswith('src/i18n/lang/') for k in files), 30)
        self.assertTrue(all(not usagi.PATH.fullmatch(k) for k in (
            'src/../test.js', 'tests/models.html', 'tools/check.js', '.git/config')))
        inventory = {usagi.PREFIX + k: v for k, v in files.items()}
        other = {'another/index.html': '0' * 64}
        actual = {**inventory, **other}
        usagi.check_additions(actual)
        self.assertEqual(actual, other)
        for key in ('index.html', 'tests/check.cjs', usagi.IMAGE):
            self.assertRaises(ValueError, usagi.check_additions,
                              {**inventory, usagi.PREFIX + key: '0' * 64})

    def test_only_reviewed_runtime_is_installed(self):
        from hashlib import sha256
        from io import BytesIO
        from zipfile import ZipFile
        import usagi
        html = (f'rel="canonical" href="{usagi.SITE}" property="og:url" content="{usagi.SITE}" '
                f'property="og:image" content="{usagi.SITE}{usagi.IMAGE}" '
                f'name="twitter:image" content="{usagi.SITE}{usagi.IMAGE}" '
                'name="twitter:card" content="summary_large_image"').encode()
        def archive(rev, body):
            out = BytesIO()
            with ZipFile(out, 'w') as bundle:
                base = f'{usagi.NAME}-{rev}/'
                bundle.writestr(base + 'index.html', body)
                bundle.writestr(base + 'tests/check.cjs', b'private test')
            return out.getvalue()

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            def install(expected, actual):
                pin = ('1' * 40, {'index.html': sha256(expected).hexdigest()})
                with patch.object(usagi, 'manifest', return_value=pin):
                    usagi.install(root, lambda rev: archive(rev, actual))
            self.assertRaises(ValueError, install, html, html+b' ')
            self.assertRaises(ValueError, install, b'no card', b'no card')
            self.assertFalse((root / usagi.NAME).exists())
            install(html, html)
            self.assertEqual(list((root / usagi.NAME).iterdir()), [root / usagi.NAME / 'index.html'])


class IrregularRelease(TestCase):
    def test_original_listing_and_retry_fix_restore_the_same_source(self):
        import irregular_lab as i
        key = i.DIRECTORY
        before = ('\n'.join(anchor for anchor, _ in i.EDITS[key])).encode()
        after = i.rewrite(key, before)
        old, new = (x.encode() for x in i.RETRY_EDIT)
        prior = after.replace(new, old)
        self.assertNotEqual(prior, after)
        with patch.multiple(i, INDEX_HASH=i.digest(after), INDEX_HASH_PREVIOUS=i.digest(prior)):
            self.assertEqual(i.remove(key, prior), before)
            self.assertEqual(i.add(key, i.remove(key, prior)), after)
            self.assertRaises(ValueError, i.remove, key, prior+b'changed')
            self.assertRaises(ValueError, i.add, key, before+old)

    def test_failed_reads_keep_the_last_count_and_share_the_one_minute_limit(self):
        import counts_browser_origin as origin
        import irregular_lab as i
        import kubitori_counts
        import usagi_lab
        import santa_lab
        import korenanda_lab
        import hashigo_lab
        import sruatnec_lab
        import joya_lab
        # Exercise only the checked-in counter code, without loading the site.
        code = kubitori_counts.DETAIL_COUNT
        for old, new in [*origin._RULES, *usagi_lab.COUNT_EDITS, *i.EDITS[i.DIRECTORY], *santa_lab.EDITS[i.DIRECTORY],
                         *korenanda_lab.EDITS[i.DIRECTORY], *hashigo_lab.EDITS[i.DIRECTORY], *sruatnec_lab.EDITS[i.DIRECTORY],
                         *joya_lab.EDITS[i.DIRECTORY]]:
            if old in code:
                code = code.replace(old, new, 1)
        self.assertIn(i.RETRY_EDIT[1], code)
        node = os.environ.get('LAB_TEST_NODE', 'node')
        subprocess.run([node, '--input-type=module'], text=True, check=True, timeout=10, input="""
          import assert from 'node:assert/strict';
          const publishedStats = true, store = new Map(), calls = [];
          let now = 1000, value;
          const Date = {now: () => now}, navigator = {};
          const localStorage = {getItem:k=>store.get(k) ?? null, setItem:(k,v)=>store.set(k,v)};
          function normalizeStats(row) {
            const n = row?.totalPlayCount ?? row?.total_play_count;
            return Number.isSafeInteger(n) && n >= 0 ? {totalPlayCount:n} : null;
          }
          async function requestGameStats(name, args) {
            calls.push([name, args.p_game_slug]);
            if (value === undefined) throw Error('503');
            return [{total_play_count:value}];
          }
          function tab() {
        """ + code + """
            return liveCounters;
          }
          const a=tab(), b=tab();
          for (const slug of ['bonnoumekkyaku_joyanokane','sruatnec','100m_hashigo','korenanda','santa_-flyingdisc','irregular','usagi_no_hoshihiroi','kubitori_hyakushou']) {
            value=undefined;
            calls.length=0;
            assert.equal(await a.get(slug).read(), null);
            now+=59999;
            value=0;
            assert.equal(await b.get(slug).read(), null);
            now++;
            assert.deepEqual(await b.get(slug).read(), {totalPlayCount:0});
            now+=60000;
            value=72;
            assert.deepEqual(await a.get(slug).read(), {totalPlayCount:72});
            now+=60000;
            value=-1;
            assert.deepEqual(await b.get(slug).read(), {totalPlayCount:72});
            assert.deepEqual(await a.get(slug).read(), {totalPlayCount:72});
            assert.deepEqual(calls, Array(4).fill(['get_game_play_stats',slug]));
          }
        """)

    def test_irregular_listing_and_count_are_independent(self):
        import irregular_lab as i
        import lab_update as lab
        self.assertEqual(len(i.TITLES), 15)
        self.assertEqual(len(i.DESCRIPTIONS), 15)
        self.assertTrue(all(i.TITLES + i.DESCRIPTIONS))
        self.assertTrue(i.ITEM['playOnly'])
        self.assertEqual(i.ITEM['url'], 'https://chameleonjp.com/irregular/')
        # Exercise each edit without reading files from a live website.
        for key in (i.DIRECTORY, i.SENDER):
            fixture = ('\n'.join(anchor for anchor, _ in i.EDITS[key])).encode()
            candidate = i.rewrite(key, fixture)
            with patch.object(i, 'INDEX_HASH' if key == i.DIRECTORY else 'SENDER_HASH', lab.digest(candidate)):
                self.assertEqual(i.add(key, fixture), candidate)
                self.assertEqual(i.remove(key, candidate), fixture)
                self.assertEqual(i.remove(key, fixture), fixture)
                self.assertRaises(ValueError, i.remove, key, candidate + b'changed')
                self.assertRaises(ValueError, i.add, key, fixture + fixture)
            if key == i.DIRECTORY:
                self.assertIn(b'makeLiveCounter("irregular", "irregular")', candidate)
                self.assertIn(b'[farmer, bunny, irregular]', candidate)
                self.assertIn(b'["irregular/", "assets/images/share.jpg"]', candidate)
            else:
                self.assertIn(b"play.slug!=='usagi_no_hoshihiroi'&&play.slug!=='irregular'", candidate)

    def test_irregular_guide_restores_all_previous_editions(self):
        import irregular_lab as i
        import usagi_lab as u
        import lab_update as lab
        import kubitori_card as farmer
        import korenanda_lab as quiz
        import joya_lab as bell
        old = b'<title>Lab</title>' + lab.SLOT + lab.CARD + quiz.SLOT.encode() + bell.SLOT.encode() + b'other works'
        with patch.object(farmer, 'GUIDE_SERVED', lab.digest(old)), patch.object(lab, 'GUIDE_AFTER', lab.digest(old)):
            prior = farmer.guide(old)
            guide = farmer.title_edit(lab.GUIDE, prior)
            with patch.dict(u.story_hidden.PUBLIC, {lab.GUIDE: lab.digest(prior)}):
                previous = u.rewrite(i.GUIDE, guide)
                new = i.add(i.GUIDE, previous)
                self.assertEqual(new.count(b'id="title-irregular"'), 1)
                self.assertEqual(new.count(b'id="title-usagi_no_hoshihiroi"'), 1)
                self.assertEqual(lab.guide_bytes(previous), old)
                self.assertEqual(lab.guide_bytes(new), old)
                import santa_lab as santa
                current = santa.rewrite(lab.GUIDE, new)
                self.assertEqual(lab.guide_bytes(current), old)
                self.assertEqual(current.count(b'id="title-santa_-flyingdisc"'), 1)
                listed = quiz.rewrite(lab.GUIDE, current)
                self.assertEqual(lab.guide_bytes(listed), old)
                self.assertEqual(listed.count(b'id="title-korenanda"'), 1)
                self.assertIn((quiz.SLOT + quiz.ENTRY).encode(), listed)
                self.assertIn((quiz.SITE + 'thumbnail.png').encode(), listed)
                self.assertEqual((len(quiz.TITLES), len(quiz.DESCRIPTIONS)), (15, 15))
                self.assertRaises(ValueError, lab.guide_bytes, listed + quiz.ENTRY.encode())
                self.assertRaises(ValueError, lab.guide_bytes, listed.replace(b'korenanda/thumbnail.png', b'wrong.jpg'))
                import hashigo_lab as ladder
                latest = ladder.rewrite(lab.GUIDE, listed)
                self.assertEqual(lab.guide_bytes(latest), old)
                self.assertEqual(latest.count(b'id="title-100m_hashigo"'), 1)
                self.assertIn(lab.SLOT + ladder.ENTRY.encode(), latest)
                self.assertIn((ladder.SITE + 'assets/home.jpg').encode(), latest)
                self.assertEqual((len(ladder.TITLES), len(ladder.DESCRIPTIONS)), (15, 15))
                self.assertRaises(ValueError, lab.guide_bytes, latest + ladder.ENTRY.encode())
                self.assertRaises(ValueError, lab.guide_bytes, latest.replace(b'100m_hashigo/assets/home.jpg', b'wrong.jpg'))
                import sruatnec_lab as race
                updated = race.rewrite(lab.GUIDE, latest)
                self.assertEqual(lab.guide_bytes(updated), old)
                self.assertEqual(updated.count(b'id="title-sruatnec"'), 1)
                self.assertIn(lab.SLOT + race.ENTRY.encode(), updated)
                self.assertIn((race.SITE + 'assets/images/share.jpg').encode(), updated)
                self.assertEqual((len(race.TITLES), len(race.DESCRIPTIONS)), (15, 15))
                self.assertRaises(ValueError, lab.guide_bytes, updated + race.ENTRY.encode())
                self.assertRaises(ValueError, lab.guide_bytes, updated.replace(b'sruatnec/assets/images/share.jpg', b'wrong.jpg'))
                latest = bell.rewrite(lab.GUIDE, updated)
                self.assertEqual(lab.guide_bytes(latest), old)
                self.assertIn(bell.GUIDE_LINK.encode(), latest)
                self.assertEqual(lab.guide_bytes(latest.replace(bell.GUIDE_LINK.encode(), b'')), old)
                self.assertRaises(ValueError, lab.guide_bytes, latest.replace(b'?lang=', b'?stale='))
                self.assertEqual(latest.count(('id="title-' + bell.NAME + '"').encode()), 1)
                self.assertIn((bell.SLOT + bell.ENTRY).encode(), latest)
                self.assertIn((bell.SITE + 'share/joya-bell.jpg').encode(), latest)
                self.assertEqual((len(bell.TITLES), len(bell.DESCRIPTIONS)), (15, 15))
                self.assertTrue(bell.ITEM['playOnly'])
                self.assertRaises(ValueError, lab.guide_bytes, latest + bell.ENTRY.encode())
                self.assertRaises(ValueError, lab.guide_bytes, latest.replace(b'joya-bell.jpg', b'changed.jpg'))
                self.assertIn((santa.SITE + santa.IMAGE).encode(), current)
                self.assertNotIn(b'/santa_-flyingdisc/', current)
                previous_url = current.replace(b'/santa_flyingdisc/', b'/santa_-flyingdisc/')
                self.assertEqual(lab.guide_bytes(previous_url), old)
                self.assertRaises(ValueError, lab.guide_bytes, current + santa.ENTRY.encode())
                self.assertRaises(ValueError, lab.guide_bytes, current.replace(b'preview.jpg', b'wrong.jpg'))
                self.assertRaises(ValueError, lab.guide_bytes, new + i.ENTRY.encode())
                self.assertRaises(ValueError, lab.guide_bytes, new.replace(b'/irregular/', b'/wrong/'))

    def test_only_pinned_files_are_accepted(self):
        import irregular as game
        _, files = game.manifest()
        self.assertFalse(any(game.PATH.fullmatch(k) for k in
            ('src/../tools.js', 'tests/test.js', 'docs/game.md', 'tools/share_image.js', '.git/config')))
        runtime = {game.PREFIX + k: v for k, v in files.items()}
        other = {'index.html': '0' * 64}
        actual = {**other, **runtime}
        game.check_additions(actual)
        self.assertEqual(actual, other)
        for key in ('index.html', 'src/config.js', 'assets/video/wake.mp4', 'tools/share_image.js'):
            self.assertRaises(ValueError, game.check_additions,
                              {**runtime, game.PREFIX + key: '0' * 64})
        del runtime[game.PREFIX + game.IMAGE]
        self.assertRaises(ValueError, game.check_additions, runtime)

    def test_audio_requires_exact_bytes_even_with_alternate_mime(self):
        from hashlib import sha256
        import irregular as game
        pin = ('1' * 40, {'index.html': sha256(b'home').hexdigest(),
                          'assets/sounds/b1.mp3': sha256(b'sound').hexdigest()})
        def check(body, mime):
            def fetch(url):
                return (body, mime) if url.endswith('.mp3') else (b'home', b'text/html')
            game.verify_live(fetch)
        with patch.object(game, 'manifest', return_value=pin), patch('time.sleep'):
            for mime in (b'audio/mpeg', b'audio/mp3', b'application/octet-stream'):
                check(b'sound', mime)
            self.assertRaises(ValueError, check, b'changed', b'audio/mp3')
            self.assertRaises(ValueError, check, b'sound', b'text/html')

    def test_unverified_archive_cannot_write_files(self):
        from io import BytesIO
        from zipfile import ZipFile
        import irregular as game
        rev, _ = game.manifest()
        out = BytesIO()
        with ZipFile(out, 'w') as bundle:
            bundle.writestr(f'{game.NAME}-{rev}/index.html', b'wrong release')
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, 'content mismatch'):
                game.install(root, lambda _: out.getvalue())
            self.assertFalse((root / game.NAME).exists())


class SantaRelease(TestCase):
    def test_santa_rename_keeps_the_counter_and_downloads_the_current_repository(self):
        import santa
        rev, _ = santa.manifest()
        self.assertEqual(santa.GAME_ID, 'santa_-flyingdisc')
        self.assertEqual(santa.SITE, 'https://chameleonjp.com/santa_flyingdisc/')
        with patch.object(santa.subprocess, 'check_output', return_value=b'zip') as fetch:
            self.assertEqual(santa.download(rev), b'zip')
            self.assertEqual(fetch.call_args.args[0][-1],
                             f'https://codeload.github.com/chameleonjp-lab/santa_flyingdisc/zip/{rev}')

    def test_santa_has_a_separate_action_card_and_counter(self):
        import santa_lab as s
        import canonical
        self.assertEqual(len(s.TITLES), 15)
        self.assertEqual(len(s.DESCRIPTIONS), 15)
        self.assertEqual(s.ITEM['title'], '12月26日のサンタ')
        self.assertTrue(s.ITEM['playOnly'])
        self.assertEqual(canonical.routes()[s.GAME_ID], s.SITE)
        self.assertNotIn(s.GAME_ID, canonical.GAMES)
        previous = '\n'.join(old for old, _ in s.EDITS[s.DIRECTORY]).encode()
        current = s.rewrite(s.DIRECTORY, previous)
        self.assertIn(b'makeLiveCounter("santa_-flyingdisc", "disc-santa")', current)
        self.assertIn(b'[farmer, bunny, irregular, santa]', current)
        self.assertIn(b'["santa_flyingdisc/", "assets/images/preview.jpg"]', current)
        self.assertNotIn(b'/santa_-flyingdisc/', current)
        self.assertEqual(s.rewrite(s.DIRECTORY, current, reverse=True), previous)
        self.assertRaises(ValueError, s.rewrite, s.DIRECTORY, previous + previous)

    def test_only_reviewed_runtime(self):
        import santa
        _, files = santa.manifest()
        self.assertIn('assets/audio/snow-swing.mp3', files)
        self.assertTrue(santa.EFFECTS <= files.keys())
        self.assertTrue({'js/i18n.js', 'js/locales.js'} <= files.keys())
        site = {santa.PREFIX + key: digest for key, digest in files.items()}
        for key in ('tests/sound.cjs', santa.MUSIC, *santa.EFFECTS, 'index.html', 'js/result.js',
                    'js/i18n.js', 'js/locales.js',
                    'assets/images/delivery.webp', 'assets/images/preview.jpg', 'js/starts.js', 'vendor/three.min.js', 'vendor/mochiy.woff'):
            with self.assertRaises(ValueError):
                santa.check_additions({**site, santa.PREFIX + key: '0' * 64})
        site['index.html'] = 'unchanged'
        santa.check_additions(site)
        self.assertEqual(site, {'index.html': 'unchanged'})

    def test_wrong_archive_writes_nothing(self):
        from io import BytesIO
        from zipfile import ZipFile
        import santa
        rev, files = santa.manifest()
        out = BytesIO()
        with ZipFile(out, 'w') as bundle:
            bundle.writestr(f'santa_flyingdisc-{rev}/{next(iter(files))}', b'wrong release')
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, 'content mismatch'):
                santa.install(Path(tmp), lambda _: out.getvalue())
            self.assertFalse((Path(tmp) / santa.NAME).exists())


class NailStudio(TestCase):
    def test_inventory_is_exact_and_isolated(self):
        import nail_art as nails
        _, files = nails.manifest()
        self.assertEqual(nails.SITE, 'https://chameleonjp.com/my_nail_is/')
        self.assertEqual(len(files), 60)
        for i in range(25):
            self.assertIn(f'tips/{i}.webp', files)
        self.assertIn('film-controls.css', files)
        for name in nails.DESIGNS:
            self.assertIn(f'sets/{name}.webp', files)
            self.assertIn(f'sets/{name}-small.webp', files)
        other = {'index.html': 'unchanged', 'nail_art_other/index.html': 'other'}
        from hashlib import sha256
        site = {**other, **{nails.PREFIX + k: v for k, v in files.items()}}
        self.assertRaises(ValueError, nails.check_additions, dict(site))
        site['nail_art/index.html'] = sha256(nails.REDIRECT).hexdigest()
        for old_path in ('nail_art/index.html', 'nail_art/studio.js'):
            self.assertRaises(ValueError, nails.check_additions, {**site, old_path: '0' * 64})
        for key in [*files, 'src/start.js', '.openai/hosting.json', '../index.html']:
            with self.assertRaises(ValueError):
                nails.check_additions({**site, nails.PREFIX + key: '0' * 64})
        nails.check_additions(site)
        self.assertEqual(site, other)

    def test_only_verified_dist_is_copied(self):
        from hashlib import sha256
        from io import BytesIO
        from zipfile import ZipFile
        import nail_art as nails
        rev, files = nails.manifest()
        pins = {key: sha256(key.encode()).hexdigest() for key in files}
        for error in ('missing', 'changed', 'extra', 'missing-set', 'changed-thumb', 'extra-set',
                      'missing-tip', 'changed-tip', 'extra-tip', None):
            buf = BytesIO()
            prefix = f'{nails.REPO}-{rev}/'
            with ZipFile(buf, 'w') as z:
                z.writestr(prefix + 'src/dev.js', 'never served')
                for key in files:
                    if error == 'missing' and key == 'THREE-LICENSE.txt':
                        continue
                    if error == 'missing-set' and key == 'sets/glass.webp':
                        continue
                    if error == 'missing-tip' and key == 'tips/0.webp':
                        continue
                    changed = (error == 'changed-tip' and key == 'tips/23.webp') or error == 'changed' or (error == 'changed-thumb' and key == 'sets/winter-small.webp')
                    z.writestr(prefix + 'dist/' + key, 'wrong' if changed else key)
                if error == 'extra':
                    z.writestr(prefix + 'dist/../wrong', 'extra')
                if error == 'extra-tip':
                    z.writestr(prefix + 'dist/tips/25.webp', 'extra')
                if error == 'extra-set':
                    z.writestr(prefix + 'dist/sets/other.webp', 'extra')
            with TemporaryDirectory() as tmp, patch.object(nails, 'manifest', return_value=(rev, pins)):
                root = Path(tmp)
                if error:
                    self.assertRaises(ValueError, nails.install, root, lambda _: buf.getvalue())
                    self.assertFalse(list(root.iterdir()))
                else:
                    nails.install(root, lambda _: buf.getvalue())
                    self.assertEqual((root / 'nail_art/index.html').read_bytes(), nails.REDIRECT)
                    self.assertIn(b'location.replace("/my_nail_is/" + location.search + location.hash)', nails.REDIRECT)
                    base = root / nails.NAME
                    self.assertEqual({p.relative_to(base).as_posix(): p.read_text()
                                      for p in base.rglob('*') if p.is_file()},
                                     {k: k for k in files})

    def test_live_root_mime_and_full_size_models(self):
        from hashlib import sha256
        import nail_art as nails
        rev, files = nails.manifest()
        body = b'x' * 5215544
        self.assertGreater(nails.MAX_FILE, len(body))
        with patch.object(nails.subprocess, 'check_output', return_value=body + b'\n200 model/gltf-binary'):
            self.assertEqual(nails.public_file(nails.SITE + 'Salon_L.glb'), (body, b'model/gltf-binary'))
        pins = {key: sha256(key.encode()).hexdigest() for key in files}

        def fetch(url):
            if url == 'https://chameleonjp.com/nail_art/':
                return nails.REDIRECT, b'text/html'
            key = url.removeprefix(nails.SITE) or 'index.html'
            mime = {'.js': b'text/javascript', '.css': b'text/css', '.html': b'text/html'}
            return key.encode(), mime.get(Path(key).suffix, b'application/octet-stream')

        with patch.object(nails, 'manifest', return_value=(rev, pins)), patch.object(nails.time, 'sleep'):
            nails.verify_live(fetch)
            self.assertRaises(ValueError, nails.verify_live, lambda url:
                              (b'old', b'text/html') if url.endswith('/nail_art/') else fetch(url))
            for key in ('', 'studio.js', 'Salon_R.glb', 'film-controls.css',
                        'sets/glass.webp', 'sets/winter-small.webp', 'tips/24.webp'):
                def wrong(url):
                    if url == nails.SITE + key:
                        return (key.encode() if key.endswith(('.js', '.css')) else b'old'), b'text/html'
                    return fetch(url)
                self.assertRaises(ValueError, nails.verify_live, wrong)


class Joya(TestCase):
    def test_languages_reach_game_from_guide(self):
        import joya_lab as b
        run = """
        const listeners = {}, link = {};
        let locale;
        const window = {LabI18n:{getLanguage:()=>locale}};
        const document = {
          querySelector:q=>q === '#title-"""+ b.NAME +""" a' ? link : null,
          addEventListener:(e,f)=>listeners[e]=f
        };
        """ + b.GUIDE_LINK.split('<script>')[1].split('</script>')[0] + """
        for (locale of 'ja en es pt-BR zh-Hans fr de ko ru it zh-Hant id tr vi th ja'.split(' ')){
          for (const type of ['DOMContentLoaded', 'lab-language-change']) {
            link.href = '';
            listeners[type]();
            if (link.href !== '""" + b.SITE + """?lang='+locale) throw Error(type + ' ' + locale);
          }
        }"""
        subprocess.run([os.environ.get('LAB_TEST_NODE','node'), '--input-type=module'],
                       text=True, input=run, check=True, timeout=10)

    def test_release_rejects_unapproved_assets_and_private_preview(self):
        from hashlib import sha256
        from io import BytesIO
        from zipfile import ZipFile
        import joya
        rev, files = joya.manifest()
        self.assertEqual(len(files), 61)
        self.assertEqual(len([k for k in files if k.startswith('lang/')]), 15)
        self.assertEqual([k for k in files if k.endswith('.jpg')], ['share/joya-bell.jpg'])
        self.assertRaises(ValueError, joya.unique, [('A', 1), ('A', 1)])
        inventory = {joya.PREFIX + k: v for k, v in files.items()}
        for key in (*files, 'demo.js', '../index.html'):
            self.assertRaises(ValueError, joya.check_additions, {**inventory, joya.PREFIX + key: 'bad'})
        inventory['index.html'] = 'unchanged'
        joya.check_additions(inventory)
        self.assertEqual(inventory, {'index.html': 'unchanged'})
        for mode in ('missing', 'bad', 'extra', 'preview', 'wrong-share', 'ok'):
            batch = {k:k.encode() for k in files}
            batch['index.html'] = (
                f'rel="canonical" href="{joya.SITE}" property="og:url" content="{joya.SITE}" '
                f'property="og:image" content="{joya.SITE}share/joya-bell.jpg" '
                f'name="twitter:image" content="{joya.SITE}share/joya-bell.jpg"').encode()
            batch['game/share.js'] = b'wrong' if mode == 'wrong-share' else joya.SITE.encode()
            if mode == 'preview':
                batch['game/game.js'] = b'previewEnding'
            pins = {k:sha256(b).hexdigest() for k,b in batch.items()}
            if mode == 'missing':
                del batch['lang/ja.js']
            if mode == 'bad':
                batch['game/starts.js'] = b'changed'
            if mode == 'extra':
                batch['../unexpected.js'] = b'unexpected'
            buf = BytesIO()
            prefix = f'{joya.NAME}-{rev}/'
            with ZipFile(buf, 'w') as z:
                z.writestr(prefix + 'tests/sample.mjs', b'not for release')
                z.writestr(prefix + 'dist/.nojekyll', b'')
                for k,b in batch.items():
                    z.writestr(prefix + 'dist/' + k,b)
            with TemporaryDirectory() as tmp, patch.object(joya,'manifest',return_value=(rev,pins)):
                root = Path(tmp)
                if mode != 'ok':
                    self.assertRaises(ValueError, joya.install, root, lambda _:buf.getvalue())
                    self.assertFalse(list(root.iterdir()))
                else:
                    joya.install(root, lambda _:buf.getvalue())
                    self.assertEqual({p.relative_to(root / joya.NAME).as_posix():p.read_bytes()
                                      for p in root.rglob('*') if p.is_file()}, batch)

    def test_bell_and_thumbnail_readback(self):
        from hashlib import sha256
        import joya
        rev, files = joya.manifest()
        pins = {k:sha256(k.encode()).hexdigest() for k in files}
        def fetch(url):
            self.assertTrue(url.startswith(joya.SITE))
            name = url[len(joya.SITE):] or 'index.html'
            mime = {'.html':b'text/html', '.css':b'text/css', '.js':b'text/javascript', '.jpg':b'image/jpeg'}
            return name.encode(), mime.get(Path(name).suffix,b'application/octet-stream')
        with patch.object(joya, 'manifest',return_value=(rev,pins)), patch.object(joya.time,'sleep'):
            joya.verify_live(fetch)
            for path in ('', 'game/starts.js', 'share/joya-bell.jpg'):
                wrong = lambda url:(b'wrong',b'text/html') if url == joya.SITE + path else fetch(url)
                self.assertRaises(ValueError, joya.verify_live, wrong)


class Sruatnec(TestCase):
    def test_release_is_isolated(self):
        import sruatnec as race
        rev, files = race.manifest()
        self.assertEqual(race.SITE, 'https://chameleonjp.com/sruatnec/')
        self.assertEqual(len(files), 144)
        self.assertEqual(len([k for k in files if k.endswith('.glb')]), 6)
        self.assertEqual(len([k for k in files if k.endswith('.wav')]), 27)
        self.assertEqual(len([k for k in files if k.endswith('.mp3')]), 29)
        self.assertGreater(race.MAX_FILE, 9648612)
        self.assertRaises(ValueError, race.unique, [('x', 1), ('x', 2)])
        keep = {'index.html': 'home', 'sruatnec_other/index.html': 'other'}
        packages = {**keep, **{race.PREFIX + k: v for k, v in files.items()}}
        self.assertRaises(ValueError, race.check_additions, {})
        for key in (*files, '../index.html', '.openai/hosting.json', 'tools/order.py'):
            changed = {**packages, race.PREFIX + key: 'wrong'}
            self.assertRaises(ValueError, race.check_additions, changed)
        race.check_additions(packages)
        self.assertEqual(packages, keep)

    def test_stage_only_reviewed_game(self):
        from hashlib import sha256
        from io import BytesIO
        from zipfile import ZipFile, ZipInfo
        import sruatnec as race
        rev, files = race.manifest()
        pins = {k: sha256(k.encode()).hexdigest() for k in files}
        prefix = f'sruatnec-{rev}/'
        for variant in ('missing', 'changed', 'extra', 'link', None):
            buf = BytesIO()
            with ZipFile(buf, 'w') as z:
                z.writestr(prefix + 'tests/test.js', 'test')
                for key in files:
                    name = prefix + 'dist/' + key
                    if key == 'assets/models/Centaur.glb':
                        if variant == 'missing':
                            continue
                        if variant == 'link':
                            link = ZipInfo(name)
                            link.external_attr = 0o120777 << 16
                            z.writestr(link, key)
                            continue
                    broken = variant == 'changed' and key == 'js/render/pixels.wasm'
                    z.writestr(name, 'incorrect' if broken else key)
                if variant == 'extra':
                    z.writestr(prefix + 'dist/../extra.js', 'wrong')
            with TemporaryDirectory() as tmp, patch.object(race, 'manifest', return_value=(rev, pins)):
                root = Path(tmp)
                fetch = lambda _: buf.getvalue()
                if variant:
                    self.assertRaises(ValueError, race.install, root, fetch)
                    self.assertFalse(list(root.iterdir()))
                else:
                    race.install(root, fetch)
                    contents = {p.relative_to(root).as_posix(): p.read_text()
                                for p in root.rglob('*') if p.is_file()}
                    self.assertEqual(contents, {race.PREFIX + k: k for k in pins})

    def test_public_root_and_files(self):
        from hashlib import sha256
        import sruatnec as race
        rev, files = race.manifest()
        pins = {k: sha256(k.encode()).hexdigest() for k in files}

        def fetch(url):
            self.assertTrue(url.startswith(race.SITE))
            key = url.removeprefix(race.SITE) or 'index.html'
            mime = {'.html': b'text/html', '.css': b'text/css', '.js': b'text/javascript'}
            return key.encode(), mime.get(Path(key).suffix, b'application/octet-stream')

        with patch.object(race, 'manifest', return_value=(rev, pins)), patch.object(race.time, 'sleep'):
            race.verify_live(fetch)
            for path in ('', 'js/render/runner-worker.js', 'assets/models/Human.glb', 'assets/images/share.jpg'):
                def stale(url):
                    if url == race.SITE + path:
                        return (path.encode() if path.endswith('.js') else b'old'), b'text/html'
                    return fetch(url)
                self.assertRaises(ValueError, race.verify_live, stale)


class Jimaku(TestCase):
    def test_release_is_isolated(self):
        import jimaku as game
        rev, files = game.manifest()
        self.assertEqual(game.SITE, 'https://chameleonjp.com/jimaku_challenge/')
        self.assertEqual(len(files), 89)
        self.assertEqual(len([k for k in files if k.endswith('.mp4')]), 23)
        self.assertEqual(len([k for k in files if k.endswith('.mjs')]), 14)
        self.assertEqual(len(game.DUBS), 14)
        for locale in game.DUBS:
            for template in ('ui/{}.json', 'stories/{}.json', 'audio/{}.bin'):
                self.assertIn(template.format(locale), files)
        self.assertIn('ui/ja.json', files)
        self.assertIn('stories/ja.json', files)
        self.assertIn('assets/bulletin.m4a', files)
        self.assertRaises(ValueError, game.unique, [('x', 1), ('x', 2)])
        keep = {'index.html': 'home', 'jimaku_challenge_other/index.html': 'other'}
        packages = {**keep, **{game.PREFIX + k: v for k, v in files.items()}}
        self.assertRaises(ValueError, game.check_additions, {})
        for key in (*files, '../index.html', '.openai/hosting.json', 'tools/order.py'):
            changed = {**packages, game.PREFIX + key: 'wrong'}
            self.assertRaises(ValueError, game.check_additions, changed)
        game.check_additions(packages)
        self.assertEqual(packages, keep)

    def test_no_unreviewed_sources(self):
        import jimaku as game
        rev, files = game.manifest()
        for bad in ('dist/test.html', 'assets/news-24.mp4', '../index.html', 'answer.txt'):
            pin = json.dumps(dict(commit=rev, files={**files, bad: '0' * 64})).encode()
            with patch.object(Path, 'read_bytes', return_value=pin):
                self.assertRaises(ValueError, game.manifest)

    def test_stage_only_reviewed_game(self):
        from hashlib import sha256
        from io import BytesIO
        from zipfile import ZipFile, ZipInfo
        import jimaku as game
        rev, files = game.manifest()
        pins = {k: sha256(k.encode()).hexdigest() for k in files}
        prefix = f'jimaku_challenge-{rev}/'
        for variant in ('missing', 'changed', 'extra', 'link', None):
            buf = BytesIO()
            with ZipFile(buf, 'w') as z:
                z.writestr(prefix + 'tests/export-browser.html', 'test')
                for key in files:
                    name = prefix + 'dist/' + key
                    if key == 'assets/news-23.mp4':
                        if variant == 'missing':
                            continue
                        if variant == 'link':
                            link = ZipInfo(name)
                            link.external_attr = 0o120777 << 16
                            z.writestr(link, key)
                            continue
                    broken = variant == 'changed' and key == 'game.js'
                    z.writestr(name, 'incorrect' if broken else key)
                if variant == 'extra':
                    z.writestr(prefix + 'dist/../extra.js', 'wrong')
            with TemporaryDirectory() as tmp, patch.object(game, 'manifest', return_value=(rev, pins)):
                root = Path(tmp)
                fetch = lambda _: buf.getvalue()
                if variant:
                    self.assertRaises(ValueError, game.install, root, fetch)
                    self.assertFalse(list(root.iterdir()))
                else:
                    game.install(root, fetch)
                    contents = {p.relative_to(root).as_posix(): p.read_text()
                                for p in root.rglob('*') if p.is_file()}
                    self.assertEqual(contents, {game.PREFIX + k: k for k in pins})

    def test_public_root_and_files(self):
        from hashlib import sha256
        import jimaku as game
        rev, files = game.manifest()
        pins = {k: sha256(k.encode()).hexdigest() for k in files}

        def fetch(url):
            self.assertTrue(url.startswith(game.SITE))
            key = url.removeprefix(game.SITE) or 'index.html'
            mime = {'.html': b'text/html', '.css': b'text/css', '.js': b'text/javascript',
                    '.mjs': b'application/javascript', '.txt': b'text/plain',
                    '.mp4': b'video/mp4', '.m4a': b'audio/mp4', '.jpg': b'image/jpeg',
                    '.bin': b'application/octet-stream', '.json': b'application/json'}
            return key.encode(), mime.get(Path(key).suffix, b'application/octet-stream')

        with patch.object(game, 'manifest', return_value=(rev, pins)), patch.object(game.time, 'sleep'):
            game.verify_live(fetch)
            for path in ('', 'game.js', 'assets/news-23.mp4', 'ad-slot.mjs', 'assets/intro.m4a',
                         'assets/bulletin.m4a', 'audio/th.bin', 'ui/ja.json', 'stories/fr.json'):
                def stale(url):
                    if url == game.SITE + path:
                        return (path.encode() if path.endswith(('.js', '.mjs')) else b'old'), b'text/html'
                    return fetch(url)
                self.assertRaises(ValueError, game.verify_live, stale)


class OhMyGod(TestCase):
    def test_release_is_isolated(self):
        import ohmygod as game
        rev, files = game.manifest()
        self.assertEqual(game.SITE, 'https://chameleonjp.com/ohmygod/')
        self.assertEqual(len(files), 23)
        self.assertEqual(len([k for k in files if k.startswith('assets/audio/')]), 9)
        self.assertEqual(len([k for k in files if k.endswith('.webp')]), 9)
        self.assertRaises(ValueError, game.unique, [('x', 1), ('x', 2)])
        keep = {'index.html': 'home', 'ohmygod_other/index.html': 'other'}
        packages = {**keep, **{game.PREFIX + k: v for k, v in files.items()}}
        self.assertRaises(ValueError, game.check_additions, {})
        for key in (*files, '../index.html', '.openai/hosting.json', 'tools/order.py'):
            changed = {**packages, game.PREFIX + key: 'wrong'}
            self.assertRaises(ValueError, game.check_additions, changed)
        game.check_additions(packages)
        self.assertEqual(packages, keep)

    def test_stage_only_reviewed_game(self):
        from hashlib import sha256
        from io import BytesIO
        from zipfile import ZipFile, ZipInfo
        import ohmygod as game
        rev, files = game.manifest()
        pins = {k: sha256(k.encode()).hexdigest() for k in files}
        prefix = f'ohmygod-{rev}/'
        for variant in ('missing', 'changed', 'extra', 'link', None):
            buf = BytesIO()
            with ZipFile(buf, 'w') as z:
                z.writestr(prefix + 'tests/test.js', 'test')
                for key in files:
                    name = prefix + 'dist/' + key
                    if key == 'assets/audio/actor-3.js':
                        if variant == 'missing':
                            continue
                        if variant == 'link':
                            link = ZipInfo(name)
                            link.external_attr = 0o120777 << 16
                            z.writestr(link, key)
                            continue
                    broken = variant == 'changed' and key == 'js/game.js'
                    z.writestr(name, 'incorrect' if broken else key)
                if variant == 'extra':
                    z.writestr(prefix + 'dist/../extra.js', 'wrong')
            with TemporaryDirectory() as tmp, patch.object(game, 'manifest', return_value=(rev, pins)):
                root = Path(tmp)
                fetch = lambda _: buf.getvalue()
                if variant:
                    self.assertRaises(ValueError, game.install, root, fetch)
                    self.assertFalse(list(root.iterdir()))
                else:
                    game.install(root, fetch)
                    contents = {p.relative_to(root).as_posix(): p.read_text()
                                for p in root.rglob('*') if p.is_file()}
                    self.assertEqual(contents, {game.PREFIX + k: k for k in pins})

    def test_public_root_and_files(self):
        from hashlib import sha256
        import ohmygod as game
        rev, files = game.manifest()
        pins = {k: sha256(k.encode()).hexdigest() for k in files}

        def fetch(url):
            self.assertTrue(url.startswith(game.SITE))
            key = url.removeprefix(game.SITE) or 'index.html'
            mime = {'.html': b'text/html', '.css': b'text/css', '.js': b'text/javascript',
                    '.webp': b'image/webp', '.txt': b'text/plain'}
            return key.encode(), mime.get(Path(key).suffix, b'application/octet-stream')

        with patch.object(game, 'manifest', return_value=(rev, pins)), patch.object(game.time, 'sleep'):
            game.verify_live(fetch)
            for path in ('', 'js/game.js', 'assets/audio/actor-1.js', 'assets/scenes/start-8.webp'):
                def stale(url):
                    if url == game.SITE + path:
                        return (path.encode() if path.endswith('.js') else b'old'), b'text/html'
                    return fetch(url)
                self.assertRaises(ValueError, game.verify_live, stale)


if __name__ == '__main__':
    main()
