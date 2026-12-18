#!/usr/bin/env python3
"""
combine_score.py — Combine multiple ID source files, cross-reference against
memory.md, score via score_titles.py, all in one pass.

Usage:
    python3 scripts/combine_score.py \\
      --sources /tmp/homepage_ids.txt /tmp/search_ids.txt /tmp/by_resume_ids.txt \\
      --memory /data/.hermes/profiles/recruiter/skills/hh-job-search/references/memory.md \\
      --scorer /data/.hermes/profiles/orchestrator/skills/hh-job-search/hh-vacancy-monitor/scripts/score_titles.py

This script:
  1. Reads all source files (ID|Title per line)
  2. Merges them (later sources override earlier for duplicate IDs)
  3. Cross-references against memory.md
  4. Writes new-only IDs to /tmp/new_ids_with_titles.txt
  5. Calls score_titles.py --input /tmp/new_ids_with_titles.txt
  6. Reads the scored output and prints a summary

Cron-safe: no pipes, no subprocess stdin. Uses --input-file and --input flags.
"""
import re
import sys
import os
import subprocess
import argparse

MEMORY_DEFAULT = '/data/.hermes/profiles/recruiter/skills/hh-job-search/references/memory.md'
SCORER_DEFAULT = '/data/.hermes/profiles/orchestrator/skills/hh-job-search/hh-vacancy-monitor/scripts/score_titles.py'

SEPARATOR = '-' * 60


def read_source(path: str) -> dict[str, str]:
    """Read ID|Title file. Handles both 'ID|Title' and 'N|ID|Title' formats."""
    pairs: dict[str, str] = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            parts = line.split('|')
            if len(parts) >= 2:
                # Handle 'N|ID|Title' format (line-numbered output)
                vid = parts[-2].strip()  # second-to-last is the ID
                title = parts[-1].strip()  # last is the title
                # Validate: ID should be 6-10 digits
                if re.match(r'^\d{6,10}$', vid):
                    pairs[vid] = title
                else:
                    # Maybe it's just 'ID|Title'
                    vid2 = parts[0].strip()
                    if re.match(r'^\d{6,10}$', vid2):
                        pairs[vid2] = parts[1].strip()
    return pairs


def extract_known_ids(memory_path: str) -> set[int]:
    """Extract all vacancy IDs from memory.md."""
    with open(memory_path) as f:
        content = f.read()
    known = set()
    for m in re.finditer(r'`(\d{6,10})`', content):
        known.add(int(m.group(1)))
    for m in re.finditer(r'^-\s+(\d{6,10})', content, re.MULTILINE):
        known.add(int(m.group(1)))
    for m in re.finditer(r'(?<!\\d)(\\d{6,10})(?!\\d)', content):
        known.add(int(m.group(1)))
    return known


def main() -> None:
    parser = argparse.ArgumentParser(
        description='Combine sources, cross-reference, score HH.ru vacancies')
    parser.add_argument('--sources', nargs='+', required=True,
                        help='Source files with ID|Title per line')
    parser.add_argument('--memory', default=MEMORY_DEFAULT,
                        help='Path to memory.md')
    parser.add_argument('--scorer', default=SCORER_DEFAULT,
                        help='Path to score_titles.py')
    parser.add_argument('--no-score', action='store_true',
                        help='Skip scoring step (cross-reference only)')
    args = parser.parse_args()

    # Step 1: Merge all sources
    all_pairs: dict[str, str] = {}
    source_counts: dict[str, int] = {}
    for src in args.sources:
        pairs = read_source(src)
        source_counts[os.path.basename(src)] = len(pairs)
        all_pairs.update(pairs)

    print(f"Source files: {len(args.sources)}")
    for name, count in source_counts.items():
        print(f"  {name}: {count}")
    print(f"Total unique IDs: {len(all_pairs)}")
    print(SEPARATOR)

    # Step 2: Cross-reference
    known_ids = extract_known_ids(args.memory)
    id_set = set(int(k) for k in all_pairs.keys() if k.isdigit())
    new_ids = id_set - known_ids

    print(f"Known outcomes: {len(id_set & known_ids)}")
    print(f"Genuinely new:  {len(new_ids)}")
    print(SEPARATOR)

    if not new_ids:
        print("Nothing new to score.")
        sys.exit(0)

    # Step 3: Write new IDs with titles
    new_path = '/tmp/new_ids_with_titles.txt'
    with open(new_path, 'w') as f:
        for vid in sorted(new_ids):
            sid = str(vid)
            title = all_pairs.get(sid, "NO TITLE")
            f.write(f"{sid}|{title}\n")
    print(f"Wrote {len(new_ids)} new IDs to {new_path}")

    # Print new candidate summaries
    print("\nNew candidates (first 15 shown):")
    for i, vid in enumerate(sorted(new_ids)):
        if i >= 15:
            print(f"  ... and {len(new_ids) - 15} more")
            break
        sid = str(vid)
        title = all_pairs.get(sid, "NO TITLE")
        print(f"  {sid}|{title[:80]}")

    # Step 4: Score
    if not args.no_score and os.path.exists(args.scorer):
        print(f"\nScoring via {args.scorer}...")
        result = subprocess.run(
            ['python3', args.scorer, '--input', new_path],
            capture_output=True, text=True, timeout=60
        )
        print(result.stdout)
        if result.stderr:
            print(f"Scoring stderr:\n{result.stderr}")
    elif not args.no_score:
        print(f"Scorer not found at: {args.scorer}")
        print("Run --no-score or fix the path.")


if __name__ == '__main__':
    main()