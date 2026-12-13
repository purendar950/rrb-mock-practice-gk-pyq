#!/usr/bin/env python3
"""
rrb-mock-practice-gk-pyq / scripts/fetch_gk_pyq.py

Fetches SSC GK PYQ questions from Testbook and saves them as structured JSON
matching the rrb-mock-practice official400.json format.

Data format:
{
  "paper": "SSC CGL 2024 Tier 1",
  "year": "2024",
  "qid": "SSC-CGL-24-T1-GK-001",
  "q": "Which article...?",
  "o": ["A", "B", "C", "D"],
  "a": 0,
  "s": "<p>Solution text...</p>",
  "topic": "Polity",
  "sub": "Indian Constitution",
  "sec": "General Knowledge",
  "exam": "SSC CGL",
  "shift": "Shift 1",
  "source": "testbook"
}

Usage:
    python scripts/fetch_gk_pyq.py [force]
      force="true"  -> re-fetch all test series even if data exists
"""

import json
import os
import re
import sys
import time
import uuid
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://testbook.com"
LISTING_URL = "https://testbook.com/ssc-gk-pyp-mock-test-series"
OUTPUT_FILE = "data/gk_pyq.json"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


def log(msg):
    print(f"[fetch_gk_pyq] {msg}", flush=True)


def safe_get_text(el):
    if el is None:
        return ""
    return el.get_text(" ", strip=True)


def extract_json_from_script(html):
    """Try to extract embedded JSON data from <script id=\"__NEXT_DATA__\"> or similar."""
    patterns = [
        r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',
        r'<script[^>]*id="[^"]*state[^"]*"[^>]*>(.*?)</script>',
        r'window\.__INITIAL_STATE__\s*=\s*(\{.*?\});',
        r'window\.__NUXT__\s*=\s*(\{.*?\});',
    ]
    for pat in patterns:
        m = re.search(pat, html, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(1))
            except Exception:
                continue
    return None


def extract_questions_from_page(html, exam_name, year):
    """Extract question objects from a Testbook test-series HTML page."""
    questions = []
    data = extract_json_from_script(html)

    # Try to find questions in embedded JSON
    if data:
        q_list = find_questions_in_json(data)
        for q in q_list:
            qo = normalize_question(q, exam_name, year)
            if qo:
                questions.append(qo)
        if questions:
            return questions

    # Fallback: parse HTML directly
    soup = BeautifulSoup(html, "html.parser")

    # Look for question cards / blocks
    candidates = soup.select(
        ".question-card, .question-box, .ques-card, .q-card, "
        "[data-testid*='question'], .mcq-question, .question-item"
    )
    for el in candidates:
        q_text = safe_get_text(el.select_one(".question-text, .q-text, .question, h3, h4")) or ""
        if len(q_text) < 5:
            continue
        opts = [safe_get_text(o) for o in el.select(".option, .opt, .choice, label")]
        if len(opts) < 2:
            opts = [safe_get_text(o) for o in el.select("input[type='radio'] + label, li")]
        ans_idx = None
        for i, o in enumerate(el.select(".correct, .answer, .answer-key, [data-correct='true']")):
            ans_idx = i
            break
        sol = safe_get_text(el.select_one(".solution, .explanation, .answer-text, .ans-text"))
        qid = el.get("data-qid") or el.get("id") or str(abs(hash(q_text)))
        questions.append({
            "qid": f"{exam_name.upper().replace(' ', '-')}-{qid}",
            "q": q_text,
            "o": opts[:4] if opts else ["", "", "", ""],
            "a": ans_idx if ans_idx is not None else 0,
            "s": sol,
            "topic": "",
            "sub": "",
            "sec": "General Knowledge",
            "exam": exam_name,
            "shift": "",
            "source": "testbook",
        })
    return questions


def find_questions_in_json(obj, path=""):
    """Recursively search JSON for question-like objects."""
    results = []
    if isinstance(obj, dict):
        # Heuristic: object with 'question' or 'q' and 'options' or 'o'
        keys = set(obj.keys())
        if ("question" in keys or "q" in keys) and ("options" in keys or "o" in keys or "optionsList" in keys):
            results.append(obj)
        for k, v in obj.items():
            results.extend(find_questions_in_json(v, f"{path}.{k}" if path else k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            results.extend(find_questions_in_json(v, f"{path}[{i}]"))
    return results


def normalize_question(q, exam_name, year):
    """Normalize a raw question object into official400.json format."""
    qtext = q.get("question") or q.get("q") or ""
    if not qtext or len(qtext) < 5:
        return None
    opts = q.get("options") or q.get("o") or []
    if isinstance(opts, dict):
        opts = [opts.get(k, "") for k in sorted(opts.keys())]
    opts = [str(o) for o in opts][:4]
    while len(opts) < 4:
        opts.append("")
    ans = q.get("answer", q.get("a", 0))
    if isinstance(ans, str):
        # Try to map letter to index
        letter_map = {"A": 0, "B": 1, "C": 2, "D": 3, "a": 0, "b": 1, "c": 2, "d": 3}
        ans = letter_map.get(ans.strip().upper(), 0)
    try:
        ans = int(ans)
    except Exception:
        ans = 0
    sol = q.get("solution") or q.get("s") or q.get("explanation") or ""
    if isinstance(sol, list):
        sol = " ".join(str(s) for s in sol)
    sol = str(sol)
    qid = q.get("questionId") or q.get("qid") or q.get("id") or str(abs(hash(qtext)))
    topic = q.get("topic") or q.get("subject") or ""
    sub = q.get("subtopic") or q.get("sub") or ""
    return {
        "paper": exam_name,
        "year": str(year),
        "qid": f"{exam_name.upper().replace(' ', '-')}-{qid}",
        "q": qtext,
        "o": opts,
        "a": ans,
        "s": sol,
        "topic": topic,
        "sub": sub,
        "sec": "General Knowledge",
        "exam": exam_name,
        "shift": q.get("shift", ""),
        "source": "testbook",
    }


def fetch_url(url):
    try:
        r = SESSION.get(url, timeout=30)
        r.raise_for_status()
        return r.text
    except Exception as e:
        log(f"Fetch failed: {url} -> {e}")
        return ""


def discover_test_series(html):
    """From the listing page, extract test-series links."""
    soup = BeautifulSoup(html, "html.parser")
    links = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        text = a.get_text(" ", strip=True)
        if "pyst" in href.lower() or "pyt" in href.lower() or "mock" in href.lower() or "pyq" in href.lower():
            full = urljoin(BASE_URL, href)
            if full not in [l[1] for l in links]:
                links.append((text or full, full))
    return links


def load_existing_data():
    if os.path.exists(OUTPUT_FILE):
        try:
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def save_data(data):
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    log(f"Wrote {len(data)} questions to {OUTPUT_FILE}")


def main():
    force = len(sys.argv) > 1 and sys.argv[1].lower() == "true"
    existing = load_existing_data()
    existing_qids = {q["qid"] for q in existing}

    log(f"Starting GK PYQ fetch. Existing questions: {len(existing)}")

    # Step 1: Fetch listing page
    log(f"Fetching listing: {LISTING_URL}")
    html = fetch_url(LISTING_URL)
    if not html:
        log("ERROR: Could not fetch listing page")
        sys.exit(1)

    series = discover_test_series(html)
    log(f"Discovered {len(series)} test series")
    for name, url in series[:20]:
        log(f"  - {name}: {url}")

    # Step 2: Fetch each test series
    new_questions = []
    for name, url in series:
        log(f"Processing series: {name}")
        h = fetch_url(url)
        if not h:
            continue
        qs = extract_questions_from_page(h, name, "2024")
        log(f"  Found {len(qs)} questions")
        for q in qs:
            if q["qid"] not in existing_qids:
                new_questions.append(q)
                existing_qids.add(q["qid"])

    # Step 3: Merge and save
    merged = existing + new_questions
    save_data(merged)
    log(f"Total questions: {len(merged)} (new: {len(new_questions)})")


if __name__ == "__main__":
    main()
