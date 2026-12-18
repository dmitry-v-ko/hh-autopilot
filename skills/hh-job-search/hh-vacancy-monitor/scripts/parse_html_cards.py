#!/usr/bin/env python3
"""Parse HH search page HTML with stdlib only -> compact vacancy cards JSON.
Splits the DOM at numeric-id <div> boundaries, then extracts title/company/salary
from each fragment using regex. Mirrors extract_cards.js."""
import json, re, sys

TITLE_RE = re.compile(r'<a[^>]+data-qa="(?:serp-item__title|vacancy-serp__vacancy-title)"[^>]*>(.*?)</a>', re.S)
TAG_RE = re.compile(r'<[^>]+>')

def clean(s):
    t = TAG_RE.sub(' ', s or '')
    t = re.sub(r'\s+', ' ', t).strip()
    return t

def extract_cards(html):
    # find start offsets of numeric-id divs
    id_re = re.compile(r'<div\s+id="(\d+)"', re.S)
    starts = list(id_re.finditer(html))
    cards = []
    for i, m in enumerate(starts):
        vid = m.group(1)
        seg_end = starts[i+1].start() if i+1 < len(starts) else len(html)
        seg = html[m.start():seg_end]
        tm = TITLE_RE.search(seg)
        if not tm:
            continue
        title = clean(tm.group(1))
        if not title:
            continue
        # find employer
        emp = None
        em = re.search(r'<a[^>]+data-qa="[^"]*employer[^"]*"[^>]*>(.*?)</a>', seg, re.S)
        if not em:
            em = re.search(r'<(?:span|a)[^>]*data-qa="[^"]*vacancy-serp__vacancy-employer[^"]*"[^>]*>(.*?)</(?:span|a)>', seg, re.S)
        if em:
            emp = clean(em.group(1))
        raw = clean(seg)
        m2 = re.search(r'(?:от |до )?[\d\s\u00A0\-–]+ ₽[^ ]*(?: per month)?|[0-9\u00A0\s]+₽[^ ]*(?: per month)?', raw)
        sal = re.sub(r'\s+', ' ', m2.group(0)).strip() if m2 else ''
        cards.append({'id': vid, 'title': title, 'company': emp or '', 'salary': sal, 'cardTxt': raw[:160]})
    return cards

if __name__ == '__main__':
    html = open(sys.argv[1], encoding='utf-8', errors='replace').read()
    print(json.dumps(extract_cards(html), ensure_ascii=False))
