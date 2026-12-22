"""Counts-only update from an already authenticated, verified build artifact.

Source selection is an independent release gate; byte validation is not
authentication. Never fall back to a live database or auto-enroll games.
"""
from datetime import datetime, timedelta, timezone
import json
from hashlib import sha256
import re
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from review_candidate import review

def raw_document(data):
    size_limit = 2 * 1024 * 1024
    if not 0 < len(data) <= size_limit:
        raise ValueError("Snapshot size out of range")
    def keys(entries):
        out = {}
        for name, value in entries:
            if name in out:
                raise ValueError("Duplicate JSON property: " + name)
            out[name] = value
        return out
    def reject_constant(value):
        raise ValueError("Invalid JSON constant: " + value)
    try:
        out = json.loads(data.decode("utf-8"), object_pairs_hook=keys, parse_constant=reject_constant)
    except (UnicodeError, json.JSONDecodeError) as e:
        raise ValueError("Invalid statistics document") from e
    if type(out) is not dict or set(out) != {"schema_version","generated_at","games","stats","monthly","summary"}:
        raise ValueError("Unexpected statistics document shape")
    return out

def inspect(previous, candidate, *, now=None):
    now = now or datetime.now(timezone.utc)
    new = raw_document(candidate)
    try:
        timestamp=datetime.fromisoformat(new["generated_at"])
        if not timestamp.tzinfo or not now.tzinfo:
            raise ValueError("Snapshot time must have a timezone")
        if timestamp > now + timedelta(minutes=1) or timestamp < now - timedelta(hours=3):
            raise ValueError("Approved source snapshot is stale or in the future")
        summary=new["summary"]
        windows=[summary[k] for k in ("today_plays","last_7_plays","last_30_plays")]
        if not all(type(n) is int and n>=0 for n in windows) or sorted(windows)!=windows:
            raise ValueError("Impossible cumulative time windows")
        for row in new["monthly"]:
            if set(row)!={"game_slug","play_count"} or type(row["play_count"]) is not int or row["play_count"]<0:
                raise ValueError("Invalid monthly row")
        return review(raw_document(previous),new)
    except (TypeError, KeyError, AttributeError) as e:
        raise ValueError("Unexpected statistics document types") from e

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

# Lab publishes the full counts and receipt independently of its legacy Pages
# deployment. The browser still reads only the reviewed same-origin projection.
REPOSITORY = "chameleonjp-lab/chameleonjp_lab"
SOURCE = f"https://raw.githubusercontent.com/{REPOSITORY}/lab-public-counts/"
UPSTREAM = SOURCE + "public-stats.json"
RECEIPT = SOURCE + "public-stats-receipt.json"
PUBLISHED = "https://chameleonjp.com/chameleonjp_lab/public-stats.json"
RELATIVE = Path("chameleonjp_lab/public-stats.json")

def download(url):
    from urllib.request import HTTPRedirectHandler, Request, build_opener
    if url not in (UPSTREAM, RECEIPT, PUBLISHED):
        raise ValueError("Unexpected statistics origin")
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, hdrs, newurl):
            return None
    req=Request(url,headers={"Accept":"application/json","Cache-Control":"no-cache"})
    with build_opener(NoRedirect()).open(req,timeout=12) as response:
        allowed = {"application/json"} if url == PUBLISHED else {"text/plain", "application/json"}
        if response.status!=200 or response.geturl()!=url or response.headers.get_content_type() not in allowed:
            raise ValueError("Unexpected public statistics response")
        data=response.read(2*1024*1024+1)
    return data


def read_public(url):
    if url not in (UPSTREAM, PUBLISHED):
        raise ValueError("Unexpected statistics input")
    data = download(url)
    doc = raw_document(data)
    if url == UPSTREAM:
        record = download(RECEIPT)
        if len(record) > 2048:
            raise ValueError("Unexpected statistics receipt size")
        meta = json.loads(record.decode("utf-8"))
        if (type(meta) is not dict or set(meta) != {"schema","repository","run","head","attempt","generated_at","sha256"}
                or type(meta["schema"]) is not int or meta["schema"] != 1 or meta["repository"] != REPOSITORY
                or not all(isinstance(meta[k], str) and re.fullmatch(pattern, meta[k]) for k, pattern in
                           (("head", "[0-9a-f]{40}"), ("run", "[1-9][0-9]*"), ("attempt", "[1-9][0-9]*")))
                or meta["generated_at"] != doc["generated_at"] or meta["sha256"] != sha256(data).hexdigest()):
            raise ValueError("Lab statistics receipt mismatch")
        print("Verified Lab counts from run", meta["run"], "at", meta["generated_at"])
    return data

def for_release(stage, *, fetch=read_public, now=None):
    # Existing catalog.py verifies every staged file with the approved
    # historical baseline before this is called. Preserve that gate.
    now=now or datetime.now(timezone.utc)
    path=Path(stage)/RELATIVE
    baseline=path.read_bytes()
    live=fetch(PUBLISHED)
    approved_catalog=raw_document(baseline)["games"]
    live_doc=raw_document(live)
    if live_doc["games"]!=approved_catalog:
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

if __name__=="__main__":
    import sys
    if len(sys.argv)!=2:
        raise SystemExit("usage: refresh_counts.py STAGING_DIR")
    for_release(sys.argv[1])
