"""Read the Lab publisher's checked snapshot and the canonical site's current copy."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import re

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

# Lab publishes the full counts and receipt independently of its legacy Pages
# deployment. The browser still reads only the reviewed same-origin projection.
REPOSITORY = "chameleonjp-lab/chameleonjp_lab"
SOURCE = f"https://raw.githubusercontent.com/{REPOSITORY}/lab-public-counts/"
UPSTREAM = SOURCE + "public-stats.json"
RECEIPT = SOURCE + "public-stats-receipt.json"
PUBLISHED = "https://chameleonjp.com/chameleonjp_lab/public-stats.json"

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


def counts_due(*, fetch=read_public, now=None):
    # The watcher and receiver make the same decision independently. A receipt
    # for the game files alone does not prove that current counts are public.
    current = fetch(PUBLISHED)
    candidate = fetch(UPSTREAM)
    before = datetime.fromisoformat(raw_document(current)["generated_at"])
    after = datetime.fromisoformat(raw_document(candidate)["generated_at"])
    if not before.tzinfo or not after.tzinfo:
        raise ValueError("Missing statistics timezone")
    if after <= before:
        print("Lab counts already current at", before.isoformat())
        return False
    inspect(current, candidate, now=now)
    print("New verified Lab counts available", before.isoformat(), "->", after.isoformat())
    return True
