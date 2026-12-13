# rrb-mock-practice-gk-pyq
SSC GK PYQ Mock Test Series — Questions, Answers & Solutions for rrb-mock-practice website.

## What this repo does
Automatically fetches GK (General Knowledge & General Awareness) Previous Year Questions from Testbook's SSC GK PYQ Mock Test Series and syncs them to your **rrb-mock-practice** website as structured JSON.

## Data format (matches `official400.json`)
```json
{
  "paper": "SSC CGL 2024 Tier 1",
  "year": "2024",
  "qid": "SSC-CGL-24-T1-GK-001",
  "q": "Which article of the Indian Constitution deals with...?",
  "o": ["Option A", "Option B", "Option C", "Option D"],
  "a": 0,
  "s": "<p><strong>Correct Answer:</strong> Option A ...</p>",
  "topic": "Polity",
  "sub": "Indian Constitution",
  "sec": "General Knowledge",
  "exam": "SSC CGL",
  "shift": "Shift 1",
  "source": "testbook"
}
```

## Folders
| Folder | Purpose |
|--------|---------|
| `data/` | Generated `gk_pyq.json` — all fetched questions |
| `scripts/` | Python fetch & sync scripts |
| `.github/workflows/` | Auto-sync on schedule + manual trigger |

## Setup (one-time)

```bash
# 1. Clone this repo
git clone https://github.com/purendar950/rrb-mock-practice-gk-pyq.git
cd rrb-mock-practice-gk-pyq

# 2. Install Python deps
pip install requests beautifulsoup4 lxml

# 3. Run the fetcher locally (optional)
python scripts/fetch_gk_pyq.py

# 4. Push to trigger GitHub Actions
git add -A && git commit -m "Initial GK PYQ data" && git push
```

## Auto-sync
GitHub Actions runs daily at 02:00 UTC and on every push. It:
1. Runs `scripts/fetch_gk_pyq.py` to scrape Testbook GK PYQs
2. Commits new questions to `data/gk_pyq.json`
3. Triggers a dispatch to `purendar950/rrb-mock-practice` to rebuild

## Connect to rrb-mock-practice website
Add this to your `rrb-mock-practice` repo's GitHub Actions or build step:

```yaml
- name: Fetch GK PYQ data
  run: |
    curl -L -o data/gk_pyq.json \
      https://raw.githubusercontent.com/purendar950/rrb-mock-practice-gk-pyq/main/data/gk_pyq.json
```

Then load `data/gk_pyq.json` in your frontend the same way you load `official400.json`.

## Limitations
Testbook does not expose a public API that returns question text/options/solutions. The fetch script navigates Testbook's test-series pages and extracts questions from the rendered HTML. If Testbook changes their DOM or adds CAPTCHA, the script may need updating — check GitHub Actions logs for failures.

## License
MIT — for educational exam preparation use.
```
