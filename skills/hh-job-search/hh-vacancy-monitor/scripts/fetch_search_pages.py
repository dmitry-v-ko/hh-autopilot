
#!/usr/bin/env python3
"""
fetch_search_pages.py — Download HH.ru search result pages via curl subprocess.

v2.42.0: Switched from Python urllib to curl subprocess because HH.ru blocks
Python urllib with HTTP 403 Forbidden (confirmed 2026-07-08). Curl with a
recent Chrome User-Agent bypasses this block.

Usage from cron:
    python3 fetch_search_pages.py <ai_keyword_url> <ii_keyword_url> [by_resume_url]

Output: /tmp/hh_{ai_p0, ai_p1, ii_p0, ii_p1}.html (and optionally hh_by_resume.html)
"""
import subprocess, sys

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

def fetch_curl(url, path):
    """Fetch via curl subprocess — urllib gets 403 from HH.ru."""
    cmd = [
        "curl", "-L", "-s", "-o", path, "-w", "%{size_download}",
        "-H", f"User-Agent: {UA}",
        "-H", "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "-H", "Accept-Language: ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
        url
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
        if r.returncode == 0 and r.stdout.strip().isdigit():
            size = int(r.stdout.strip())
            print(f"OK {path}: {size} bytes")
            return size
        else:
            print(f"FAIL {path}: curl exit {r.returncode} ({r.stderr.strip()})", file=sys.stderr)
            return 0
    except subprocess.TimeoutExpired:
        print(f"FAIL {path}: timeout", file=sys.stderr)
        return 0

if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("Usage: python3 fetch_search_pages.py <ai_keyword_url> <ii_keyword_url> [by_resume_url]", file=sys.stderr)
        sys.exit(1)

    ai_keyword_base_url = sys.argv[1]
    ii_keyword_base_url = sys.argv[2]
    by_resume_url = sys.argv[3] if len(sys.argv) > 3 else None

    targets = [
        ("ai_p0", ai_keyword_base_url, "/tmp/hh_ai_p0.html"),
        ("ai_p1", ai_keyword_base_url + "&page=1", "/tmp/hh_ai_p1.html"),
        ("ii_p0", ii_keyword_base_url, "/tmp/hh_ii_p0.html"),
        ("ii_p1", ii_keyword_base_url + "&page=1", "/tmp/hh_ii_p1.html"),
    ]
    
    if by_resume_url:
        targets.append(("by_resume", by_resume_url, "/tmp/hh_by_resume.html"))

    for name, url, path in targets:
        fetch_curl(url, path)
