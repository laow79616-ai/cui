#!/usr/bin/env python3
"""
GB-210 exposure & refresh patch for panel server directory (<app>/server).
Usage: patch.py <server_dir>
Patches both <server_dir>/_ssr/{desk-store,stats-refresh,x-stats}.mjs AND <server_dir>/index.mjs:
  1. disable capToday() 20,000 single-account daily reset
  2. change EXPOSURE_SLOTS = 36 -> 12 (2h refresh cycle)
  3. harden fxtwitter public per-tweet fallback (skip >19-digit IDs, WEB_UA, 8s timeout,
     latest 25 valid tweets, 150ms spacing, concurrency 2, skip bogus >19-digit n===0 IDs)
"""
import sys, glob, os, re

srv = sys.argv[1]
ssr = os.path.join(srv, "_ssr")
idx = os.path.join(srv, "index.mjs")

CAP_RE = re.compile(
    r"function capToday\(accounts\) \{\n\tconst today = impressionDay\(\);\n.*?\n\}",
    re.DOTALL
)

OLD_OTV = '''async function oneTweetView(id) {
\tif (!sincePost(id)) return null;
\ttry {
\t\tconst res = await fetch("https://api.fxtwitter.com/status/" + id, {
\t\t\theaders: {
\t\t\t\taccept: "application/json",
\t\t\t\t"user-agent": DESK_UA
\t\t\t},
\t\t\tsignal: AbortSignal.timeout(6e3)
\t\t});
\t\tif (!res.ok) return null;
\t\tconst views = (await res.json()).tweet?.views;
\t\tif (typeof views !== "number" || views < 0) return null;
\t\treturn {
\t\t\tid,
\t\t\tn: Math.floor(views)
\t\t};
\t} catch {
\t\treturn null;
\t}
}'''

NEW_OTV = '''async function oneTweetView(id) { /* gb210-fxfallback */
\tif (typeof id !== "string" || !/^\\d{8,19}$/.test(id) || !sincePost(id)) return null;
\ttry {
\t\tconst res = await fetch("https://api.fxtwitter.com/status/" + id, {
\t\t\theaders: {
\t\t\t\taccept: "application/json",
\t\t\t\t"user-agent": WEB_UA
\t\t\t},
\t\t\tsignal: AbortSignal.timeout(8e3)
\t\t});
\t\tif (!res.ok) return null;
\t\tconst views = (await res.json()).tweet?.views;
\t\tif (typeof views !== "number" || !Number.isFinite(views) || views < 0) return null;
\t\treturn {
\t\t\tid,
\t\t\tn: Math.floor(views)
\t\t};
\t} catch {
\t\treturn null;
\t}
}'''

OLD_FIN = '''\tconst stale = merged.filter((item) => !freshIds.has(item.id)).slice(-30);
\tconst updated = [];
\tlet cursor = 0;
\tconst workers = Array.from({ length: Math.min(3, stale.length) }, async () => {
\t\twhile (cursor < stale.length) {
\t\t\tconst item = stale[cursor];
\t\t\tcursor += 1;
\t\t\tconst next = await oneTweetView(item.id);
\t\t\tif (next) updated.push(next);
\t\t\tawait sleep(120);
\t\t}
\t});'''

NEW_FIN = '''\tconst stale = merged.filter((item) => !freshIds.has(item.id) && /^\\d{8,19}$/.test(item.id)).slice(-25);
\tconst updated = [];
\tlet cursor = 0;
\tconst workers = Array.from({ length: Math.min(2, stale.length) }, async () => {
\t\twhile (cursor < stale.length) {
\t\t\tconst item = stale[cursor];
\t\t\tcursor += 1;
\t\t\tconst next = await oneTweetView(item.id);
\t\t\tif (next) updated.push(next);
\t\t\tawait sleep(150);
\t\t}
\t});'''

OLD_MV = '\tfor (const item of previous ?? []) if (/^\\d{8,22}$/.test(item.id) && item.n >= 0 && sincePost(item.id)) map.set(item.id, Math.floor(item.n));'
NEW_MV = '\tfor (const item of previous ?? []) if (/^\\d{8,22}$/.test(item.id) && !(item.id.length > 19 && item.n === 0) && item.n >= 0 && sincePost(item.id)) map.set(item.id, Math.floor(item.n));'

def apply_cap(s, label):
    if "/* gb210-nocap */" in s:
        return s, "already"
    m = CAP_RE.search(s)
    assert m is not None, f"capToday not found in {label}"
    return s[:m.start()] + "function capToday(accounts) { /* gb210-nocap */\n\treturn accounts;\n}" + s[m.end():], "patched"

def apply_slots(s, label):
    if "var EXPOSURE_SLOTS = 12;" in s:
        return s, "already"
    old = "var EXPOSURE_SLOTS = 36;"
    assert s.count(old) == 1, f"EXPOSURE_SLOTS count={s.count(old)} in {label}"
    return s.replace(old, "var EXPOSURE_SLOTS = 12;", 1), "patched"

def apply_fx(s, label):
    if "/* gb210-fxfallback */" in s:
        return s, "already"
    assert s.count(OLD_OTV) == 1, f"oneTweetView count={s.count(OLD_OTV)} in {label}"
    s = s.replace(OLD_OTV, NEW_OTV, 1)
    assert s.count(OLD_FIN) == 1, f"finish stale count={s.count(OLD_FIN)} in {label}"
    s = s.replace(OLD_FIN, NEW_FIN, 1)
    assert s.count(OLD_MV) == 1, f"mergeViews count={s.count(OLD_MV)} in {label}"
    s = s.replace(OLD_MV, NEW_MV, 1)
    return s, "patched"

def patch_file(path, fns):
    s = open(path, encoding="utf-8").read()
    statuses = []
    for fn in fns:
        s, st = fn(s, os.path.basename(path))
        statuses.append(st)
    if "patched" in statuses:
        open(path, "w", encoding="utf-8").write(s)
    return "/".join(statuses)

ds_list = glob.glob(os.path.join(ssr, "desk-store.server-*.mjs"))
sr_list = glob.glob(os.path.join(ssr, "stats-refresh.server-*.mjs"))
xs_list = glob.glob(os.path.join(ssr, "x-stats.server-*.mjs"))
assert len(ds_list) == 1 and len(sr_list) == 1 and len(xs_list) == 1 and os.path.isfile(idx), "missing expected server files"

r_ds = patch_file(ds_list[0], [apply_cap])
r_sr = patch_file(sr_list[0], [apply_slots])
r_xs = patch_file(xs_list[0], [apply_fx])
r_idx = patch_file(idx, [apply_cap, apply_slots, apply_fx])
print(f"OK ssr(cap={r_ds},slots={r_sr},fx={r_xs}) idx({r_idx})")
