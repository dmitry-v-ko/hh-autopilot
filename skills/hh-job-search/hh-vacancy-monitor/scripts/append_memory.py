#!/usr/bin/env python3
"""
Append newly scored vacancies to memory.md (recruiter profile).

Reads /tmp/new_ids_with_titles.txt (from combine_score.py) and the scored
files /tmp/scored_auto.txt /tmp/scored_borderline.txt, cross-references
against existing memory.md entries, and appends only genuinely new entries
with their scores. Uses the real score_title() function from the sibling
score_titles.py module instead of defaulting to Score 2 -- this was a known
bug where Score 0 and Score 1 entries were mislabelled as Score 2 in memory.md.

Usage in cron (no shell quoting issues, no TIRITH false positives):
    python3 /data/.hermes/profiles/orchestrator/skills/hh-job-search/hh-vacancy-monitor/scripts/append_memory.py

Output: appends to memory.md, prints count of new entries added.
"""

import re
import sys
from pathlib import Path
from datetime import datetime, timezone

# Import the real scoring function from the sibling module
# This ensures every new ID gets its actual score instead of a hardcoded default
_SCRIPT_DIR = Path(__file__).parent.resolve()
sys.path.insert(0, str(_SCRIPT_DIR))
# score_title expects a raw title string, returns int 0-5
from score_titles import score_title as _score_title

MEMORY_FILE = '/data/.hermes/profiles/recruiter/skills/hh-job-search/references/memory.md'
NEW_IDS_FILE = '/tmp/new_ids_with_titles.txt'
SCORE_BORDERLINE = '/tmp/scored_borderline.txt'
SCORE_AUTO = '/tmp/scored_auto.txt'


def load_scores(path):
    """Load ID->score mapping from a scored-IDs file (pipe-separated)."""
    scores = {}
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                parts = line.split('|')
                vid = parts[0].strip()
                if vid:
                    scores[vid] = '3' if 'borderline' in path else '4-5'
    except FileNotFoundError:
        pass
    return scores


def main():
    # Read existing memory to find already-known IDs
    try:
        with open(MEMORY_FILE) as f:
            content = f.read()
    except FileNotFoundError:
        print(f'ERROR: {MEMORY_FILE} not found', file=sys.stderr)
        sys.exit(1)

    known_ids = set(re.findall(r'`(\d{6,10})`', content))

    # Load scoring results from combine_score.py output
    score3 = load_scores(SCORE_BORDERLINE)
    score45 = load_scores(SCORE_AUTO)

    # Read new IDs from combine_score.py output
    new_entries = []
    try:
        with open(NEW_IDS_FILE) as f:
            for line in f:
                line = line.strip()
                if not line or '|' not in line:
                    continue
                parts = line.split('|', 1)
                vid = parts[0].strip()
                title = parts[1].strip()
                if vid in known_ids:
                    continue

                # Determine score: prefer pipeline output (4-5 > 3), otherwise
                # use the real score_title() to avoid defaulting to Score 2.
                # This is the bugfix: previously the else branch hardcoded '2',
                # which mislabelled Score 0 and Score 1 entries in memory.md.
                if vid in score45:
                    score = score45[vid]
                elif vid in score3:
                    score = score3[vid]
                else:
                    # Use the actual scoring function instead of hardcoded default
                    score = str(_score_title(title))

                new_entries.append(f'- Vacancy `{vid}`, `{title}` -- score {score}')
    except FileNotFoundError:
        print(f'ERROR: {NEW_IDS_FILE} not found -- run combine_score.py first', file=sys.stderr)
        sys.exit(1)

    if not new_entries:
        print('0 new entries (all known in memory.md)')
        return

    # Append with timestamp header
    now = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    with open(MEMORY_FILE, 'a') as f:
        f.write('\n')
        f.write(f'## {now}\n')
        for entry in new_entries:
            f.write(entry + '\n')

    print(f'Appended {len(new_entries)} new entries to memory.md')


if __name__ == '__main__':
    main()