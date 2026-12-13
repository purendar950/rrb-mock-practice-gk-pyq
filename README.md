# rrb-mock-practice-gk-pyq

SSC GK PYQ data for the **rrb-mock-practice** website, sourced from Testbook's
**SSC GK PYP Mock Test Series (20k+ Questions)**.

## Source structure (verified from the Testbook API)

The test series `636cfd4913310b7bde6fe9f9` contains **16 exam sections / 2621 tests**
with questions for these exams and years:

| Exam | Years |
|------|-------|
| SSC CHSL PYST (New Pattern) | 2025, 2024, 2023, 2022-23, 2022, 2021, 2020, 2019, 2018 |
| SSC CGL PYST | 2026, 2025, 2024, 2023, 2022, 2021-22, 2021, 2020, 2019, 2017 |
| Delhi Police Constable PYST | 2025, 2023 (Executive), 2020, 2017 |
| SSC CPO PYST (New Pattern) | 2025, 2024, 2023, 2022, 2020, 2019, 2017 |
| SSC Stenographer PYST | 2026, 2025, 2024, 2023, 2022, 2021, 2020, 2019, 2017 |
| DP Head Constable (AWO/TPO) PYST | 2022 |
| 75 Days Hard Challenge | Test |
| PYCT | History, Geography, Polity, Economy, Arts & Culture, General Science, Miscellaneous |
| SSC GD PYST | 2026, 2025, 2024, 2023, 2021, 2019 |
| SSC MTS PYST | 2025, 2024, 2023 (September), 2023, 2022, 2021, 2019, 2017 |
| SSC JE PYST | PYCT, 2024 |
| SSC CGL PYST (Tier II) | 2023-2026 |
| SSC Selection Post PYST | Matriculation, 10+2 (Higher Secondary), Graduation and Above |
| DP Head Constable | 2025, 2022 |
| SSC CPO PYST (Old Pattern) | 2024, 2023, 2022, 2020, 2019, 2017 |
| SSC CHSL PYST (Old Pattern) | 2025, 2024, 2023, 2022-23, 2022, 2021, 2020, 2019, 2018 |

## Data layout

`data/gk_pyq.json` is a **manifest** (source name, total question count, and the
list of data files with per-file counts). The questions themselves are sharded by
exam into `data/gk_pyq_<exam>.json` files so no single file exceeds GitHub's
100 MB limit.

Each question record matches the `official400.json` schema used by rrb-mock-practice:

```json
{
  "paper": "PYST 1 - SSC CHSL 2025 - General Awareness (Held On: 12 Nov, 2025 Shift 2)",
  "year": "2025",
  "qid": "69428089f125608711ba7903",
  "q": "Which of the following ...?",
  "o": ["Option 1", "Option 2", "Option 3", "Option 4"],
  "a": 2,
  "s": "<p>The correct answer is ...</p>",
  "chapter": "Polity",
  "topic": "Indian Constitution",
  "subtopic": "Fundamental Rights"
}
```

`a` is the 0-based index of the correct option in `o`.

## How the data is fetched

Testbook has no public question API. The pipeline:

1. Reads `tb_token` from a logged-in browser profile (Playwright with persisted
   login), or from the `TESTBOOK_TOKEN` environment variable.
2. Calls `api.testbook.com/api/v2/test-series/slug?url=ssc-gk-previous-year-questions`
   to enumerate all 16 exam sections and their year subsections.
3. Calls `api.testbook.com/api/v2/test-series/{id}/tests/details` (paginated) for
   every subsection to collect all 2621 test IDs.
4. Calls `api-new.testbook.com/api/v2/tests/<id>` for each test to collect the
   question IDs, question text and options.
5. Calls `api-new.testbook.com/api/v2/questions/<qid>` for each unique question
   to get the English solution HTML, then parses the correct answer from it.

See `scripts/fetch_gk_pyq.py` for the implementation.

## Auto-sync

`.github/workflows/sync_gk_pq.yml` runs daily and on manual trigger. It needs a
`TESTBOOK_TOKEN` repository secret. It regenerates `data/gk_pyq.json` and commits
the changes.

## Website integration

The website (rrb-mock-practice) loads `data-ssc-chapter-gk-testbook.js` in
`ensureGkBanks()` and merges its quizzes/qbank into `window.MMH_SSC_CHAPTER_GK`,
so all PYQs appear under SSC → GK Practice with per-exam/per-year chapters.

## License

MIT — for educational exam preparation use.
