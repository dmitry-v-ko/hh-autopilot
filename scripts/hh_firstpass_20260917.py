#!/usr/bin/env python3
"""First-pass: reject clear all-profile mismatches, rank survivors by fit, output top candidates.
Uses config profile fits + user filters (no medicine, no dev/construction, salary floor 199k)."""
import json, re

d = json.load(open("/data/.hermes/profiles/orchestrator/state/discovery-runs/survivors_20260917.json"))
survivors = d["survivors"]

# Clear-reject keyword patterns (any profile). Roles/topics with no CMO/AI/web3-marketing fit.
REJECT_RE = [
    r"юрист|legal|counsel|compliance|comp.?liance",
    r"head of finance|финансовый менеджер|финанс|fp&a|бухгалтер|accounting|treasury|head of risk|chief risk",
    r"трейдер|trading|trader|менеджер по работе с ликвидност|exposure",
    r"инженер|engineer|разработчик|developer|ai-инженер|data scientist|ml engineer",
    r"delivery manager|release manager|devops|sre",
    r"медиц|medtech|medical|клиник|доктор|врач|pharma|стомат|БАД|longevity|концертн",
    r"девелоп|строитель|стройка|недвижим|real estate|риэлтор|удобрен|агрокомпани|export|нефте|petroleum",
    r"юрист по инвестиц|investor relations|менеджер по привлечению инвестиц|private wealth|asset management|head of vip|trust & safety|верификаци",
    r"биллинг|billing|заместитель операционного|претензион|оператор|колл-центр",
    r"куратор|наставник|стажер|детск|музыкально|автор - ведущий|ведущий.*конференц",
    r"game producer|gameplay|meta gameplay|designer|design|арт-директор",
]
rejected_first = {}
keep = []
for r in survivors:
    t = (r["title"] + " " + r.get("text","")).lower()
    reason = None
    for pat in REJECT_RE:
        if re.search(pat, t, re.I):
            reason = pat
            break
    if reason:
        rejected_first[r["id"]] = reason
    else:
        keep.append(r)

print("first-pass keep:", len(keep), "rejected:", len(rejected_first))

# Rank keep by likely fit for ranking (title-level heuristic)
def rank_score(r):
    t = (r["title"]+" "+r.get("text","")).lower()
    s = 0
    # CMO/marketing leadership
    if re.search(r"cmo|директор по маркетинг|head of marketing|cmо|смo|маркетингов", t): s += 3
    if re.search(r"growth|performance|acquisition|user acquisition|retention|affiliate|head of|директор|lead|руководит", t): s += 2
    if re.search(r"web3|crypto|blockchain|крипт|igaming|iGaming|финтех|fintech|psp|платежн|gambling|betting|crypto", t): s += 3  # web3_cmo
    if re.search(r"ai|ии|нейросет", t): s += 2
    if re.search(r"продаж|sales|коммерческ|b2b|развит", t): s += 1
    return s

ranked = sorted(keep, key=rank_score, reverse=True)
# Save for scoring pass
out = { "source": d["source"], "first_pass_kept": [ {k:r[k] for k in ("id","title","company","text","url","page")} for r in ranked ],
        "first_pass_rejected_count": len(rejected_first),
        "rejected_reasons_sample": { k:[rejected_first[k]] for k in list(rejected_first)[:0] } }
json.dump(out, open("/data/.hermes/profiles/orchestrator/state/discovery-runs/firstpass_20260917.json","w"), ensure_ascii=False, indent=1)
print("top 25 ranked:")
for r in ranked[:25]:
    print(r["id"][-4:], rank_score(r), "|", r["title"][:55], "|", r["company"][:25])
