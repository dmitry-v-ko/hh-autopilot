#!/usr/bin/env python3
"""Merge page dumps, dedupe, cross-check against ledger/rejected, output survivors for first-pass.
Durable location (not /tmp) per memory."""
import json, os, sys

BASE = "/data/.hermes/profiles/orchestrator/state"
p1 = json.load(open("/tmp/hh_disc_p1.json"))
p2 = json.load(open("/tmp/hh_disc_p2.json"))
p3 = json.load(open("/tmp/hh_disc_p3.json"))
p4 = json.load(open("/tmp/hh_disc_p4.json"))
p5 = json.load(open("/tmp/hh_disc_p5.json"))
all_rec = p1 + p2 + p3 + p4 + p5

print("raw collected:", len(all_rec))

# dedupe by id (keep first occurrence, record which pages appeared)
seen = {}
dupes = []
for r in all_rec:
    i = r["id"]
    if i in seen:
        seen[i]["pages"].append(r["page"])
        dupes.append(i)
    else:
        r["pages"] = [r["page"]]
        seen[i] = r
recs = list(seen.values())
print("unique after dedup:", len(recs), "dupes:", sorted(set(dupes)))

# Load rejected ids
rej = set()
try:
    for line in open(os.path.join(BASE, "hh_rejected_ids.txt")):
        line = line.strip()
        if line and line.isdigit():
            rej.add(line)
except Exception as e:
    print("rej err", e)
print("rejected ids loaded:", len(rej))

# Load ledger terminal ids (submitted/already applied)
led = set()
try:
    d = json.load(open(os.path.join(BASE, "..", "application-log.json")))
    rows = d if isinstance(d, list) else d.get("applications", [])
    terminal = {"submitted", "already_applied", "already_applied_on_hh"}
    for row in rows:
        if str(row.get("status")) in terminal or row.get("submission_confirmed"):
            led.add(str(row.get("vacancy_id")))
except Exception as e:
    print("led err", e)
print("ledger terminal ids:", len(led))

# pending queue ids
pend = set()
try:
    d = json.load(open(os.path.join(BASE, "hh_pending_favorites.json")))
    rows = d.get("items", []) if isinstance(d, dict) else d
    for r in rows:
        pend.add(str(r.get("id")))
except Exception as e:
    print("pend err", e)
print("pending ids:", len(pend))

# Filter: skip rej, led, pend
survivors = []
skipped_rej = skipped_led = skipped_pend = 0
for r in recs:
    i = r["id"]
    if i in rej:
        skipped_rej += 1
        continue
    if i in led:
        skipped_led += 1
        continue
    if i in pend:
        skipped_pend += 1
        continue
    survivors.append(r)
print("skipped rej:", skipped_rej, "led:", skipped_led, "pend:", skipped_pend)
print("survivors before first-pass:", len(survivors))

os.makedirs("/data/.hermes/profiles/orchestrator/state/discovery-runs", exist_ok=True)
with open("/data/.hermes/profiles/orchestrator/state/discovery-runs/survivors_20260917.json", "w") as fh:
    json.dump({"source": "CMO/Growth Crypto Web3", "survivors": survivors, "skipped": {"rej": skipped_rej, "led": skipped_led, "pend": skipped_pend}, "dupes": sorted(set(dupes))}, fh, ensure_ascii=False, indent=2)
print("saved survivors to discovery-runs")
