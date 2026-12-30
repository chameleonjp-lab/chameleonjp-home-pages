import json
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from refresh_counts import inspect, install, select, for_release, PUBLISHED, UPSTREAM

KEY="chameleonjp_lab/public-stats.json"
BASE=(Path(__file__).parent/"lab-listing-stats.json").read_bytes()
PAST=json.loads(BASE)
NOW=datetime.fromisoformat("2030-01-01T12:00:00+00:00")
def bytes_of(x): return json.dumps(x,separators=(",",":"),ensure_ascii=False).encode()
def fresh(prepared=NOW):
    d=json.loads(BASE)
    d["generated_at"]=prepared.isoformat()
    for slug,value in (("head_spinner",40),("inu_to_amayadori",1),("kubitori_hyakushou",3)):
        if slug!="head_spinner":
            d["games"].append({**d["games"][0],"game_slug":slug,"game_url":f"https://chameleonjp.com/{slug}/"})
        d["stats"][slug]={"total_play_count":value}
        if not any(row["game_slug"]==slug for row in d["monthly"]):d["monthly"].append({"game_slug":slug,"play_count":value})
    d["summary"]["total_plays"]+=44
    return d

class Refresh(TestCase):
    def test_fresh_only_updates_counts(self):
        d=fresh()
        result=json.loads(select(BASE,bytes_of(d),now=NOW))
        self.assertEqual(result["games"],PAST["games"])
        self.assertEqual(result["summary"],d["summary"])
        self.assertEqual(result["stats"]["head_spinner"],{"total_play_count":40})

    def test_future_title_changes_counts_but_does_not_appear_in_directory(self):
        d=fresh()
        d["games"].append({**d["games"][0],"game_slug":"future-game","game_url":"https://chameleonjp.com/future-game/"})
        d["stats"]["future-game"]={"total_play_count":7}
        d["summary"]["total_plays"]+=7
        projected=json.loads(select(BASE,bytes_of(d),now=NOW))
        self.assertEqual(projected["games"],PAST["games"])
        self.assertEqual(projected["stats"]["future-game"]["total_play_count"],7)
        self.assertEqual(projected["summary"]["total_plays"],d["summary"]["total_plays"])

    def test_new_games_start_at_zero_then_require_period_and_cannot_disappear(self):
        for slug in ('usagi_no_hoshihiroi', 'irregular', 'santa_-flyingdisc', 'korenanda', '100m_hashigo', 'sruatnec', 'bonnoumekkyaku_joyanokane'):
            with self.subTest(slug=slug):
                self.check_new_counter(slug)

    def check_new_counter(self, slug):
        d = fresh()
        path = "santa_flyingdisc" if slug == "santa_-flyingdisc" else slug
        d["games"].append({**d["games"][0], "game_slug":slug, "game_url":f"https://chameleonjp.com/{path}/"})
        d["stats"][slug] = {"total_play_count":0}
        first = select(BASE, bytes_of(d), now=NOW)
        when = NOW + timedelta(minutes=1)
        self.assertRaises(ValueError, select, first, bytes_of(fresh(when)), now=when)
        d["generated_at"] = when.isoformat()
        d["stats"][slug]["total_play_count"] = 2
        self.assertRaises(ValueError, select, first, bytes_of(d), now=when)
        d["monthly"].append({"game_slug":slug,"play_count":2})
        result = json.loads(select(first, bytes_of(d), now=when))
        self.assertEqual(result["stats"][slug], {"total_play_count":2})
        if path != slug:
            d["games"][-1]["game_url"] = f"https://chameleonjp.com/{slug}/"
            self.assertRaises(ValueError, select, first, bytes_of(d), now=when)
            d["games"][-1]["game_url"] = f"https://chameleonjp.com/{path}/"
        d["stats"][slug]["player_count"] = 1
        self.assertRaises(ValueError, select, first, bytes_of(d), now=when)

    def test_lab_source_requires_a_matching_publication_receipt(self):
        import lab_source as counts
        from unittest.mock import patch
        data = bytes_of(fresh())
        receipt = dict(schema=1, repository=counts.REPOSITORY, run="12", attempt="1", head="a"*40,
                       generated_at=NOW.isoformat(), sha256=counts.sha256(data).hexdigest())
        def fetch(url):
            return data if url == UPSTREAM else bytes_of(receipt)
        with patch.object(counts, "download", side_effect=fetch):
            self.assertEqual(counts.read_public(UPSTREAM), data)
            for key, bad in [("sha256", "0"*64), ("repository", "other/lab"), ("head", "main"),
                             ("generated_at", "other"), ("run", "invalid")]:
                with patch.dict(receipt, {key:bad}):
                    self.assertRaises(ValueError, counts.read_public, UPSTREAM)

    def test_count_only_refresh_and_public_confirmation(self):
        from hashlib import sha256
        from lab_source import counts_due
        from refresh_counts import verify_live
        new = bytes_of(fresh())
        self.assertTrue(counts_due(fetch=lambda url: BASE if url==PUBLISHED else new, now=NOW))
        self.assertFalse(counts_due(fetch=lambda url:new, now=NOW))
        self.assertFalse(counts_due(fetch=lambda url:new if url==PUBLISHED else BASE, now=NOW))
        bad = fresh()
        bad["stats"]["usagi_no_hoshihiroi"] = {"total_play_count":-1}
        with self.assertRaises(ValueError):
            counts_due(fetch=lambda url:BASE if url==PUBLISHED else bytes_of(bad), now=NOW)
        digest = sha256(new).hexdigest()
        replies = iter([BASE, new])
        verify_live(digest, fetch=lambda url:next(replies), delays=(0,0))
        self.assertRaises(ValueError, verify_live, digest, fetch=lambda url:BASE, delays=(0,))

    def test_old_and_future_unusable(self):
        for t in (NOW-timedelta(hours=4),NOW+timedelta(minutes=2)):
            with self.assertRaises(ValueError):
                inspect(BASE,bytes_of(fresh(t)),now=NOW)

    def test_wrong_stats_data_or_target(self):
        d=fresh()
        d["stats"]["head_spinner"]["display_name"]="example"
        with self.assertRaises(ValueError):select(BASE,bytes_of(d),now=NOW)
        d=fresh()
        next(x for x in d["games"] if x["game_slug"]=="kubitori_hyakushou")["game_url"]="https://example.org/"
        with self.assertRaises(ValueError):select(BASE,bytes_of(d),now=NOW)

    def test_only_one_staged_path_changes(self):
        with TemporaryDirectory() as temp:
            p=Path(temp)/KEY;p.parent.mkdir();p.write_bytes(BASE)
            sentinel=Path(temp)/"index.html";sentinel.write_bytes(b"untouched")
            for_release(temp,now=NOW,fetch=lambda u: BASE if u==PUBLISHED else bytes_of(fresh()))
            self.assertEqual(sentinel.read_bytes(),b"untouched")
            self.assertEqual(json.loads(p.read_bytes())["generated_at"],NOW.isoformat())

    def test_rejected_update_never_rolls_back_live(self):
        last=select(BASE,bytes_of(fresh()),now=NOW)
        with TemporaryDirectory() as temp:
            p=Path(temp)/KEY;p.parent.mkdir();p.write_bytes(BASE)
            for_release(temp,now=NOW,fetch=lambda u: last if u==PUBLISHED else b"broken")
            self.assertEqual(p.read_bytes(),last)

    def test_dont_guess_when_live_cannot_be_verified(self):
        with TemporaryDirectory() as temp:
            p=Path(temp)/KEY;p.parent.mkdir();p.write_bytes(BASE)
            def fail(url):
                self.assertEqual(url,PUBLISHED)
                raise OSError("Unavailable")
            with self.assertRaises(OSError):for_release(temp,now=NOW,fetch=fail)
            self.assertEqual(p.read_bytes(),BASE)


class CanonicalRelease(TestCase):
    def test_game_ids_and_share_urls(self):
        import canonical as site
        old = PAST["games"]
        new = site.public_games(old)
        self.assertEqual(site.public_games(new), new)
        self.assertEqual(len(site.routes()), 71)
        self.assertEqual(site.routes()["bonnoumekkyaku_joyanokane"], "https://chameleonjp.com/bonnoumekkyaku_joyanokane/")
        self.assertEqual(site.routes()["sruatnec"], "https://chameleonjp.com/sruatnec/")
        self.assertEqual(site.routes()["100m_hashigo"], "https://chameleonjp.com/100m_hashigo/")
        self.assertEqual(site.routes()["korenanda"], "https://chameleonjp.com/korenanda/")
        self.assertEqual(set(site.routes().values()), {site.SITE + "/" + name + "/" for name in site.GAMES})
        self.assertEqual(site.routes()["machigai_mikke_hard"], site.SITE + "/matigaimikke/")
        for a,b in zip(old,new):
            for k in set(a) - {"game_url","share_text"}:
                self.assertEqual(a[k], b[k])
            self.assertEqual(b["game_url"],site.routes()[a["game_slug"]])
        for url in ("https://example.org/iroate/", site.SITE + "/unknown/", site.SITE + "/iroate/?x=/"):
            self.assertRaises(ValueError, site.game_url, url)

    def test_refresh_after_migration(self):
        import canonical as site
        live = json.loads(select(BASE,bytes_of(fresh()),now=NOW))
        live["games"] = site.public_games(live["games"])
        now = NOW + timedelta(minutes=1)
        with TemporaryDirectory() as temp:
            path=Path(temp)/KEY
            path.parent.mkdir()
            path.write_bytes(BASE)
            for_release(temp,now=now,fetch=lambda u:bytes_of(live if u==PUBLISHED else fresh(now)))
            doc=json.loads(path.read_bytes())
            self.assertEqual(doc["games"],live["games"])
            self.assertEqual(doc["generated_at"],now.isoformat())
            live["games"][0]["game_url"]="https://example.org/"
            self.assertRaises(ValueError,for_release,temp,now=now,fetch=lambda u:bytes_of(live))

    def test_pinned_release_pairs_and_settings(self):
        import canonical as site
        from catalog import verify_date_rollout, DATE_TARGET_CATALOG
        from lab_update import COUNT_ONLY_SERVED
        from unittest.mock import patch
        pins = site.PINS
        self.assertEqual(set(pins["previous"]),set(pins["published"]))
        self.assertTrue(all(pins["previous"][k] != v for k,v in pins["published"].items()))
        settings=(site.HERE/"continue/index.html").read_text()
        self.assertIn("/chameleonjp_lab/records/",settings)
        self.assertNotIn(site.OLD,settings)
        self.assertNotIn("legacy=1",settings)
        with patch.dict(pins["published"],{site.DIRECTORY:site.digest(b"new"),site.CATALOG:site.digest(b"catalog")}):
            verify_date_rollout(None,DATE_TARGET_CATALOG,COUNT_ONLY_SERVED,
                                lambda url:b"catalog" if "lab-catalog.js" in url else b"new")
            self.assertRaises(ValueError,verify_date_rollout,None,DATE_TARGET_CATALOG,COUNT_ONLY_SERVED,
                              lambda url:b"catalog" if "lab-catalog.js" in url else b"old")

if __name__=="__main__":main()
