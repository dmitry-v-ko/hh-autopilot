import json, collections
from datetime import datetime
rows = json.load(open("/data/.hermes/profiles/orchestrator/application-log.json"))["applications"]

def cap(r):
    b = json.dumps(r, ensure_ascii=False).lower()
    return "captcha" in b or "robot" in b

atts = [r for r in rows if r.get("status") in ("submitted", "retry", "blocked") and r.get("timestamp")]
atts.sort(key=lambda r: str(r["timestamp"]))

buckets = collections.defaultdict(lambda: [0, 0])
prev = None
streak = 0
streak_stats = collections.defaultdict(lambda: [0, 0])
for r in atts:
    ts = datetime.fromisoformat(str(r["timestamp"]))
    if prev is not None:
        gap = (ts - prev).total_seconds() / 60
        key = "<=35min" if gap <= 35 else ("35-120min" if gap <= 120 else ">2h")
    else:
        key = "first"
    buckets[key][0] += 1 if cap(r) else 0
    buckets[key][1] += 1
    # captcha streak position: how many captchas immediately before
    pos = "0" if streak == 0 else ("1" if streak == 1 else "2+")
    streak_stats[pos][0] += 1 if cap(r) else 0
    streak_stats[pos][1] += 1
    streak = streak + 1 if cap(r) else 0
    prev = ts

print("captcha rate by gap since previous attempt:")
for k in ("first", "<=35min", "35-120min", ">2h"):
    if k in buckets:
        c, n = buckets[k]
        print(f"  {k:10s} {c}/{n} = {round(100*c/n)}%")
print("\ncaptcha rate by preceding captcha streak:")
for k in ("0", "1", "2+"):
    c, n = streak_stats[k]
    print(f"  after {k:2s} consecutive captcha(s): {c}/{n} = {round(100*c/n)}%")

print("\nsubmits per day (success rate on attempt):")
d = collections.defaultdict(lambda: [0, 0])
for r in atts:
    key = str(r["timestamp"])[:10]
    d[key][1] += 1
    if r.get("status") == "submitted":
        d[key][0] += 1
for k in sorted(d)[-9:]:
    s, n = d[k]
    print(f"  {k}: {s}/{n} submitted")
