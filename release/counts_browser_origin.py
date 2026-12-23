"""Pinned, reversible statistics-only transform after the full catalog check."""
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
import os

DIRECTORY = "chameleonjp_lab/index.html"
BEFORE = "50288f8efac2fea1d27d7a7f3aae71c7946ff10947a87ac806730db87955d2f0"
AFTER = "d4251ff4a1a112dc52e3d54d4cd967666797ad3bfaeed950a72ec9527f35539f"
_RULES = (
    ("snapshotPromise = fetch(\"https://chameleonjp-lab.github.io/chameleonjp_lab/public-stats.json\", {credentials:\"omit\", redirect:\"error\", cache:\"no-cache\", signal:AbortSignal.timeout(8000)}).catch(() => fetch(\"./public-stats.json\", {credentials:\"omit\", redirect:\"error\", cache:\"no-cache\", signal:AbortSignal.timeout(4000)}))", "snapshotPromise = fetch(\"./public-stats.json\", {credentials:\"omit\", redirect:\"error\", cache:\"no-cache\", signal:AbortSignal.timeout(4000)})"),
    ("              if (Date.parse(data.generated_at) < Date.parse(previousSnapshot.generated_at) ||", "              const newest = Date.parse(data.generated_at), previousTime = Date.parse(previousSnapshot.generated_at);\n              if (newest < previousTime || (newest === previousTime && JSON.stringify(data) !== JSON.stringify(previousSnapshot)) ||"),
    ("liquid:doc.stats.liquid_reversi.total_play_count};", "liquid:doc.stats.liquid_reversi.total_play_count,\n          farmer:normalizeStats(doc.stats.kubitori_hyakushou, true)?.totalPlayCount ?? null};"),
    ("            lastPublishedSummary = snapshot;", "            lastPublishedSummary = snapshot;\n            displayFarmerAggregate();"),
    ("      updateSummaryBasis();\n      summaryMessage.textContent = \"\";", "      updateSummaryBasis();\n      summaryMessage.textContent = publishedStats && hasBasis && Date.now() - summarySnapshotTime(asOf) > 3 * 3600000\n        ? \"前回確認した集計です。更新待ち\" : \"\";"),
    ("    function statsHtml(game) {\n", "    function statsHtml(game) {\n      if (publishedStats && game.slug === farmerSlug) return `<div class=\"stats\"><div class=\"stat-box\" id=\"plays-box-${farmerSlug}\"><span class=\"stat-label\">実験場集計（累計）</span><span class=\"stat-value\" id=\"plays-${farmerSlug}\">確認中</span><small id=\"farmer-aggregate-time\"></small></div><div class=\"stat-box\"><span class=\"stat-label\">作品速報（累計）</span><span class=\"stat-value\" id=\"farmer-flash\">確認中</span></div></div>`;\n"),
    ("    const farmerKey = \"lab:plays:v1:\" + farmerSlug;", "    const farmerKey = (publishedStats ? \"lab:rpc-plays:v2:\" : \"lab:plays:v1:\") + farmerSlug;"),
    ("        const snapshot = await fetchGameStats(game);\n        const fallback = snapshot?.totalPlayCount", "        if (publishedStats) return previous;\n        const snapshot = await fetchGameStats(game);\n        const fallback = snapshot?.totalPlayCount"),
    ("    async function loadStats(game) {\n", "    function displayFarmerAggregate() {\n      const counter = document.getElementById(`plays-${farmerSlug}`);\n      if (!publishedStats || !counter) return;\n      const basis = lastPublishedSummary;\n      counter.textContent = Number.isSafeInteger(basis?.farmer) ? formatNumber(basis.farmer) + \"回\" : \"未確認\";\n      const when = document.getElementById(\"farmer-aggregate-time\");\n      if (when) when.textContent = basis?.asOf ? new Date(basis.asOf).toLocaleString(\"ja-JP\", {timeZone:\"Asia/Tokyo\", hourCycle:\"h23\"}) + \" JST時点\" : \"\";\n    }\n\n    async function loadStats(game) {\n      if (publishedStats && game.slug === farmerSlug) {\n        const flash = document.getElementById(\"farmer-flash\");\n        displayFarmerAggregate();\n        const live = await farmerCount(game);\n        if (!flash?.isConnected) return null;\n        flash.textContent = Number.isSafeInteger(live?.totalPlayCount) ? formatNumber(live.totalPlayCount) + \"回\" : \"未確認\";\n        return live;\n      }\n"),
    ("      if (game.slug === farmerSlug) {\n        const recent = normalizeStats(cachedFarmerCount(), true);", "      if (game.slug === farmerSlug) {\n        if (publishedStats) { displayFarmerAggregate(); return true; }\n        const recent = normalizeStats(cachedFarmerCount(), true);"),
)

def digest(body):
    return sha256(body).hexdigest()

def rewrite(body):
    for a, b in _RULES:
        a, b = a.encode(), b.encode()
        if body.count(a) != 1:
            raise ValueError("Unrecognized statistics change anchor")
        body = body.replace(a, b, 1)
    return body

def transform(body):
    if digest(body) != BEFORE:
        raise ValueError("Unknown pre-transform Lab directory")
    out = rewrite(body)
    if digest(out) != AFTER:
        raise ValueError("Unexpected transformed Lab directory")
    return out

def restore_title_version(body):
    from usagi_lab import original
    body = original(DIRECTORY, body)
    version = digest(body)
    if version == BEFORE:
        return body
    if version != AFTER:
        raise ValueError("Unknown transformed Lab directory")
    for a, b in reversed(_RULES):
        a, b = a.encode(), b.encode()
        if body.count(b) != 1:
            raise ValueError("Unrecognized reverse statistics change anchor")
        body = body.replace(b, a, 1)
    if digest(body) != BEFORE:
        raise ValueError("Unexpected restored Lab directory")
    return body

def apply(root):
    target = Path(root) / DIRECTORY
    if target.is_symlink():
        raise ValueError("Cannot replace a linked Lab directory file")
    current = target.read_bytes()
    updated = transform(current)
    if restore_title_version(updated) != current:
        raise ValueError("Non-reversible Lab directory change")
    temp = None
    try:
        with NamedTemporaryFile(dir=target.parent, prefix=".counts-origin-", delete=False) as f:
            temp = Path(f.name)
            f.write(updated)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, target)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        raise SystemExit("usage: counts_browser_origin.py STAGING_DIR")
    apply(sys.argv[1])
    import usagi_lab
    usagi_lab.stage(Path(sys.argv[1]))
    import canonical
    canonical.install(Path(sys.argv[1]))
