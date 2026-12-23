"""Counts-only update from an already authenticated, verified build artifact.

Source selection is an independent release gate; byte validation is not
authentication. Never fall back to a live database or auto-enroll games.
"""
from datetime import datetime, timedelta, timezone
import json
from hashlib import sha256
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from lab_source import PUBLISHED, UPSTREAM, inspect, raw_document, read_public

RELATIVE = Path("chameleonjp_lab/public-stats.json")


def select(previous, candidate, *, now=None):
    result=inspect(previous,candidate,now=now)
    return (json.dumps(result["candidate"],ensure_ascii=False,separators=(",",":"))+"\n").encode()

def install(path, candidate, *, now=None):
    """For a staged disposable tree only; do not deploy or mutate a live DB."""
    path=Path(path)
    payload=select(path.read_bytes(),candidate,now=now)
    temp=None
    try:
        with NamedTemporaryFile(dir=path.parent,prefix=".counts-",delete=False) as f:
            temp=Path(f.name)
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp,path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)

def for_release(stage, *, fetch=read_public, now=None):
    # Existing catalog.py verifies every staged file with the approved
    # historical baseline before this is called. Preserve that gate.
    now=now or datetime.now(timezone.utc)
    path=Path(stage)/RELATIVE
    baseline=path.read_bytes()
    live=fetch(PUBLISHED)
    approved_catalog=raw_document(baseline)["games"]
    live_doc=raw_document(live)
    from canonical import public_games
    if live_doc["games"] not in (approved_catalog, public_games(approved_catalog)):
        raise ValueError("Current public listing changed; rebuild against the current approved baseline")
    live_stamp=datetime.fromisoformat(live_doc["generated_at"])
    old_stamp=datetime.fromisoformat(raw_document(baseline)["generated_at"])
    if not live_stamp.tzinfo or not old_stamp.tzinfo or not old_stamp <= live_stamp <= now+timedelta(minutes=1):
        raise ValueError("Current public snapshot time is unexpected")
    if live != baseline:
        # Revalidate the last accepted projection, even when aged. This
        # cannot turn its timestamp into a fresh advancement.
        live_shape={**live_doc,"games":approved_catalog}
        if not {"head_spinner","inu_to_amayadori","kubitori_hyakushou"} <= set(live_shape["stats"]):
            raise ValueError("Cannot verify the last-known-good count snapshot")
        for k in ("total_plays","today_plays","last_7_plays","last_30_plays","ranked_players"):
            n=live_shape["summary"][k]
            if type(n) is not int or n<0:
                raise ValueError("Unexpected last-known-good count")
    try:
        next_bytes=fetch(UPSTREAM)
        if raw_document(next_bytes)["generated_at"]==live_doc["generated_at"]:
            selected=live
            print("Counts: same timestamp; retain the last confirmed published version")
        else:
            result=inspect(live,next_bytes,now=now)
            selected=(json.dumps(result["candidate"],ensure_ascii=False,separators=(",",":"))+"\n").encode()
            print("Counts: staged validated newer snapshot; separate aggregate-vs-rows difference",
                  result["difference"])
    except (OSError, ValueError) as e:
        selected=live
        # Only the approved endpoints are requested; never print response
        # bodies or send error details to another service.
        print("Counts refresh rejected; retained identical published bytes:",str(e))
    if selected == baseline:
        return
    temp=None
    try:
        with NamedTemporaryFile(dir=path.parent,prefix=".counts-",delete=False) as f:
            temp=Path(f.name)
            f.write(selected)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp,path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    if path.read_bytes()!=selected:
        raise ValueError("Statistics write was not reproduced")

def verify_live(expected, *, fetch=read_public, delays=(0, 5, 15, 30)):
    import time
    for delay in delays:
        time.sleep(delay)
        try:
            live = fetch(PUBLISHED)
            if sha256(live).hexdigest() == expected:
                print("Verified deployed Lab counts on chameleonjp.com at", raw_document(live)["generated_at"])
                return
        except (OSError, ValueError):
            pass
    raise ValueError("Public Lab counts do not match the verified package")


if __name__=="__main__":
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == "verify":
        verify_live(sys.argv[2])
    elif len(sys.argv) == 2:
        root = Path(sys.argv[1])
        for_release(root)
        from canonical import public_games
        path = root / RELATIVE
        doc = raw_document(path.read_bytes())
        doc["games"] = public_games(doc["games"])
        path.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")
        if "GITHUB_OUTPUT" in os.environ:
            with open(os.environ["GITHUB_OUTPUT"], "a") as output:
                print("counts=" + sha256((root / RELATIVE).read_bytes()).hexdigest(), file=output)
    else:
        raise SystemExit("usage: refresh_counts.py STAGING_DIR | verify SHA256")
