from datetime import datetime
import json,sys
from pathlib import Path
from urllib.parse import urlsplit
import re

EXTRA={"inu_to_amayadori","kubitori_hyakushou"}
COUNT_ONLY=EXTRA | {"head_spinner"}
# Match the publishing branch. Keep the original Santa ID and its renamed route.
ROUTES = {"santa_-flyingdisc": "santa_flyingdisc"}
NEW_COUNTERS = {"usagi_no_hoshihiroi", "irregular", *ROUTES, "korenanda",
                "100m_hashigo", "sruatnec", "bonnoumekkyaku_joyanokane"}
SUMMARY={"ranked_players","total_plays","today_plays","last_7_plays","last_30_plays"}

def ordered(rows,k):
    result={row[k]:row for row in rows}
    if len(rows)!=len(result):
        raise ValueError("duplicate row: "+k)
    return result

def review(old,new):
    old_at,new_at=(datetime.fromisoformat(x['generated_at']) for x in (old,new))
    if not old_at.tzinfo or not new_at.tzinfo or not old_at < new_at:
        raise ValueError("new snapshot must have a later timezone-aware cut")
    if new["schema_version"]!=1 or set(new["summary"])!=SUMMARY:
        raise ValueError("unexpected aggregate shape")
    if not all(type(v) is int and v>=0 for v in new["summary"].values()):
        raise ValueError("unexpected aggregate")
    if new["summary"]["total_plays"]<old["summary"]["total_plays"]:
        raise ValueError("aggregate lifetime decreased")
    catalog=ordered(old["games"],"game_slug")
    incoming=ordered(new["games"],"game_slug")
    if not set(catalog) <= set(incoming):
        raise ValueError("approved games are missing from the statistics source")
    for slug in set(incoming) - set(catalog):
        url=urlsplit(incoming[slug]["game_url"])
        if (not re.fullmatch(r"[a-z0-9_-]{1,96}",slug) or url.scheme!="https"
                or url.netloc!="chameleonjp.com" or url.query or url.fragment):
            raise ValueError("new statistics row is not on the canonical domain")
    if set(new["stats"])!=set(incoming):
        raise ValueError("statistics and source catalog disagree")
    # Accept the transition snapshot, but never drop the counter once published.
    count_only = COUNT_ONLY.copy()
    count_only.update(slug for slug in NEW_COUNTERS if slug in incoming or slug in old['stats'])
    if not all(k in incoming and incoming[k]["game_url"]==f"https://chameleonjp.com/{ROUTES.get(k,k)}/" for k in count_only):
        raise ValueError("counts-only target is not the canonical new domain")
    monthly=ordered(new["monthly"],"game_slug")
    for slug, stats in new["stats"].items():
        names=set(stats)
        allowed=({"total_play_count"},) if slug in count_only else (
            ({"total_play_count","player_count"},) if slug in catalog else
            ({"total_play_count"}, {"total_play_count","player_count"}))
        if names not in allowed or not all(type(n) is int and n>=0 for n in stats.values()):
            raise ValueError("unexpected statistics: "+slug)
        if stats["total_play_count"]<old["stats"].get(slug,{}).get("total_play_count",0):
            raise ValueError("individual lifetime decreased: "+slug)
    for slug in count_only:
        if slug not in new["stats"]:
            raise ValueError("missing counts-only statistics: "+slug)
        # A newly listed game has no row until its first accepted start.
        if slug in NEW_COUNTERS and slug not in monthly and new["stats"][slug]["total_play_count"] == 0:
            continue
        n=monthly.get(slug,{}).get("play_count",-1)
        if type(n) is not int or not 0<=n<=new["stats"][slug]["total_play_count"]:
            raise ValueError("missing/inconsistent period: "+slug)
    sum_rows=sum(x["total_play_count"] for x in new["stats"].values())
    return {"candidate":{**new,"games":old["games"]},
            "lifetime_published":new["summary"]["total_plays"],"sum_per_game_lifetime":sum_rows,
            "difference":sum_rows-new["summary"]["total_plays"]}

if __name__=="__main__":
    old,new=(json.loads(Path(f).read_bytes()) for f in sys.argv[1:3])
    review_result=review(old,new)
    if review_result["difference"]:
        print("Diagnostic only; aggregate mismatch",review_result["difference"])
    out=Path("candidate-not-for-deploy.json")
    out.write_text(json.dumps(review_result.pop("candidate"),ensure_ascii=False,separators=(",",":"))+"\n")
    print(json.dumps(review_result))
