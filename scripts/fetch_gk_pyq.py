#!/usr/bin/env python3
"""
Fetch ALL SSC GK PYQs from Testbook's "SSC GK PYP Mock Test Series (20k+ Questions)".

Pipeline (mirrors the persisted-login Playwright approach):
  1. Get auth token (tb_token) from a logged-in Testbook browser profile.
  2. Read the test-series detail API to enumerate every exam section and
     year subsection (2621 tests across 16 exams).
  3. For each test, call /api/v2/tests/<id> to collect question IDs, text and
     options, plus exam/year metadata.
  4. For each unique question ID, call /api/v2/questions/<id> to get the
     English solution HTML, then parse the correct-answer option index.
  5. Write data/gk_pyq.json in the rrb-mock-practice official400.json format:
     { paper, year, qid, q, o, a, s }

Usage:
    TESTBOOK_TOKEN=<jwt> python scripts/fetch_gk_pyq.py
    # or, with a Playwright profile:
    TB_PROFILE=/path/to/profile python scripts/fetch_gk_pyq.py
"""

import json
import os
import re
import sys
import time
import html as htmlmod
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

SERIES_ID = "636cfd4913310b7bde6fe9f9"
SERIES_URL = "https://testbook.com/ssc-gk-previous-year-questions/test-series"
API_TEST_SERIES = "https://api.testbook.com/api/v2/test-series"
API_NEW = "https://api-new.testbook.com/api/v2"
OUTPUT = "data/gk_pyq.json"

TOKEN = os.environ.get("TESTBOOK_TOKEN", "").strip()
if not TOKEN:
    print("ERROR: set TESTBOOK_TOKEN (JWT tb_token) in environment", file=sys.stderr)
    sys.exit(1)

HEADERS = {
    "Cookie": f"auth_code={TOKEN}; tb_token={TOKEN}",
    "X-Tb-Client": "web,1.4",
    "User-Agent": "Mozilla/5.0 (Linux; Android) AppleWebKit/537.36 Chrome/120 Safari/537.36",
}
SESSION = requests.Session()
SESSION.headers.update(HEADERS)

ENT = {
    "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'",
    "&nbsp;": " ", "&lsquo;": "'", "&rsquo;": "'", "&ldquo;": '"',
    "&rdquo;": '"', "&hellip;": "…",
}


def dec(s):
    if not s:
        return ""
    for k, v in ENT.items():
        s = s.replace(k, v)
    return s


def strip_tags(s):
    if not s:
        return ""
    return re.sub(r"<[^>]*>", " ", dec(s)).strip()


def norm(s):
    s = strip_tags(s).lower()
    s = re.sub(r"[^a-z0-9 ]", "", s)
    return " ".join(s.split())


def extract_a(sol_html, options):
    t = dec(sol_html)
    m = re.search(r"correct answer is", t, re.I)
    if not m:
        return -1
    seg = t[m.end():]
    cut = seg.find("</p>")
    if cut >= 0:
        seg = seg[:cut]
    mo = re.search(r"Option\s*(\d+)", seg, re.I)
    if mo:
        n = int(mo.group(1))
        if 1 <= n <= len(options):
            return n - 1
    txt = " ".join(strip_tags(seg).split())
    mm = re.search(r"is\s+(.*?)(?:\.|$)", txt, re.S)
    cand = mm.group(1).strip() if mm else txt
    for i, o in enumerate(options):
        no, nc = norm(o), norm(cand)
        if no == nc or (no and nc in no) or (nc and no in nc):
            return i
    return -1


def get_json(url, tries=8):
    for attempt in range(tries):
        try:
            r = SESSION.get(url, timeout=30)
            if r.status_code == 429:
                time.sleep(4 + attempt * 5)
                continue
            if not r.ok:
                time.sleep(2)
                continue
            j = r.json()
            if j.get("success"):
                return j
        except Exception:
            time.sleep(2)
    return None


def get_series_sections():
    url = f"{API_TEST_SERIES}/slug?url=ssc-gk-previous-year-questions&language=English"
    j = get_json(url)
    if not j:
        return []
    details = (j.get("data") or {}).get("details", {})
    return details.get("sections", [])


def get_tests(section_id, subsection_id):
    tests = []
    skip = 0
    limit = 200
    while True:
        url = (f"{API_TEST_SERIES}/{SERIES_ID}/tests/details?"
               f"sectionId={section_id}&subSectionId={subsection_id}"
               f"&skip={skip}&limit={limit}&testType=all&language=English")
        j = get_json(url)
        batch = ((j or {}).get("data") or {}).get("tests", [])
        for t in batch:
            tests.append({
                "id": t.get("id"), "title": t.get("title"),
                "exam": "", "year": "", "qCount": t.get("questionCount", 0),
            })
        if len(batch) < limit:
            break
        skip += limit
        if skip > 600:
            break
    return tests


def collect_all_test_ids(sections):
    all_tests = []
    for s in sections:
        for ss in s.get("subsections", []):
            tests = get_tests(s.get("id"), ss.get("id"))
            for t in tests:
                t["exam"] = s.get("name", "")
                t["year"] = ss.get("name", "")
            all_tests.extend(tests)
            print(f"  {s.get('name')} / {ss.get('name')}: {len(tests)} tests", flush=True)
    uniq = {t["id"]: t for t in all_tests if t["id"]}
    return list(uniq.values())


def parse_test(t):
    url = f"{API_NEW}/tests/{t['id']}?auth_code={TOKEN}&language=English"
    j = get_json(url)
    out = {}
    if not j:
        return out
    data = j.get("data", {})
    title = data.get("title") or t.get("title", "")
    for sec in data.get("sections", []):
        for q in sec.get("questions", []):
            if not q or not q.get("_id"):
                continue
            en = q.get("en", {})
            qtext = dec(en.get("value", ""))
            opts = [dec(o.get("value", "")) for o in en.get("options", [])]
            if not qtext or len(opts) < 2:
                continue
            out[q["_id"]] = {
                "exam": t.get("exam", ""), "year": t.get("year", ""),
                "title": title, "q": qtext, "o": opts,
            }
    return out


def parse_question(qid):
    url = f"{API_NEW}/questions/{qid}?auth_code={TOKEN}&language=English"
    j = get_json(url)
    if not j or not j.get("data"):
        return None
    en = j["data"].get("en", {})
    q = dec(en.get("value", ""))
    o = [dec(x.get("value", "")) for x in en.get("options", [])]
    sol = en.get("sol", [])
    if isinstance(sol, list):
        sol_text = "\n".join(p.get("value", "") for p in sol if isinstance(p, dict))
    elif isinstance(sol, str):
        sol_text = sol
    else:
        sol_text = ""
    s = dec(sol_text)
    a = extract_a(sol_text, o) if o and s else -1
    return {"qid": qid, "q": q, "o": o, "a": a, "s": s}


def main():
    print("Reading series structure...", flush=True)
    sections = get_series_sections()
    tests = collect_all_test_ids(sections)
    print(f"Total unique tests: {len(tests)}", flush=True)

    print("Fetching tests (question IDs)...", flush=True)
    qmeta = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(parse_test, t): t for t in tests}
        for i, fut in enumerate(as_completed(futs), 1):
            for qid, rec in fut.result().items():
                qmeta.setdefault(qid, rec)
            if i % 100 == 0:
                print(f"  tests {i}/{len(tests)}, qids {len(qmeta)}", flush=True)

    print(f"Fetching {len(qmeta)} question details...", flush=True)
    details = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(parse_question, qid): qid for qid in qmeta}
        for i, fut in enumerate(as_completed(futs), 1):
            rec = fut.result()
            if rec:
                details[rec["qid"]] = rec
            if i % 500 == 0:
                print(f"  questions {i}/{len(qmeta)}", flush=True)

    records = []
    for qid, meta in qmeta.items():
        d = details.get(qid, {})
        q = d.get("q") or meta.get("q", "")
        o = d.get("o") or meta.get("o", [])
        if not q or len(o) < 2:
            continue
        ym = re.search(r"(19|20)\d{2}", str(meta.get("year", "")))
        year = ym.group(0) if ym else "2026"
        records.append({
            "paper": meta.get("title", meta.get("exam", "SSC GK PYQ")),
            "year": year, "qid": qid, "q": q, "o": o,
            "a": d.get("a", -1) if d.get("a", -1) >= 0 else 0,
            "s": d.get("s", ""),
        })

    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=1)
    print(f"Wrote {len(records)} questions to {OUTPUT}", flush=True)


if __name__ == "__main__":
    main()
