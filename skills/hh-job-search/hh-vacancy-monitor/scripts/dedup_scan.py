#!/usr/bin/env python3
"""Dedup scanned HH vacancies against known state."""
import json, re, os

SCANNED = "/tmp/all_search_ids.txt"          # id|title from 3 pages
REJ = "/data/.hermes/profiles/orchestrator/state/hh_rejected_ids.txt"
APPLIED = "/tmp/applied_ids.txt"
FAVORITES = "/tmp/fav_ids.txt"                # live favorites from HH
PENDING = "/tmp/pending_ids.txt"
OUT = "/tmp/unseen_candidates.txt"

scanned = {}
with open(SCANNED) as f:
    for line in f:
        line = line.strip()
        if "|" in line:
            vid, title = line.split("|", 1)
            scanned[vid] = title

reject = set()
with open(REJ) as f:
    for line in f:
        line = line.strip()
        if line.isdigit():
            reject.add(line)

applied = set()
with open(APPLIED) as f:
    for line in f:
        line = line.strip()
        if line.isdigit():
            applied.add(line)

fav = set()
if os.path.exists(FAVORITES):
    with open(FAVORITES) as f:
        for line in f:
            line = line.strip()
            if line.isdigit():
                fav.add(line)

pending = set()
if os.path.exists(PENDING):
    with open(PENDING) as f:
        for line in f:
            line = line.strip()
            if line.isdigit():
                pending.add(line)

unseen = {}
for vid, title in scanned.items():
    if vid in reject or vid in applied or vid in fav or vid in pending:
        continue
    unseen[vid] = title

print(f"scanned={len(scanned)} reject_hit={len(set(scanned)&reject)} applied_hit={len(set(scanned)&applied)} fav_hit={len(set(scanned)&fav)} pending_hit={len(set(scanned)&pending)} unseen={len(unseen)}")

with open(OUT, "w") as f:
    for vid in sorted(unseen):
        f.write(f"{vid}|{unseen[vid]}\n")

# details of exclusion hits
print("--- fav hit in scan ---")
for vid in sorted(set(scanned) & fav):
    print(f"  {vid}|{scanned[vid]}")
print("--- applied hit in scan ---")
for vid in sorted(set(scanned) & applied):
    print(f"  {vid}|{scanned[vid]}")
print("--- reject hit in scan (first 30) ---")
for i, vid in enumerate(sorted(set(scanned) & reject)):
    if i >= 30: break
    print(f"  {vid}|{scanned[vid]}")
