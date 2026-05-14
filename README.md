# Job Agent

A self-hosted job search assistant that scrapes job listings from multiple sources, scores them against your resume using a local or cloud LLM, and surfaces the best matches in a clean web dashboard.

No subscriptions, no tracking, no data sent to third parties unless you explicitly configure a paid LLM backend.

<img width="1505" height="825" alt="image" src="https://github.com/user-attachments/assets/8594f05f-df07-4a62-ba8b-4efb8170e992" />

---

## Features

- Scrapes jobs from 7+ sources (LinkedIn, Remotive, RemoteOK, We Work Remotely, Himalayas, Jobicy, Working Nomads)
- Scores each job 0–100 against your resume using an LLM
- Supports local models (Ollama, LM Studio) and cloud APIs (OpenAI, Anthropic, Gemini)
- Filters out irrelevant roles before the LLM call — saves tokens
- Location and remote-work awareness built into scoring
- Runs on a schedule (every 12 hours by default) or on-demand
- Lightweight web dashboard — view, filter, and open jobs directly

---

## Quick Start

### 1. Clone and install

```bash
git clone https://github.com/your-username/job-finder.git
cd job-finder
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
```

Open `.env` and set at minimum:

```env
LLM_BACKEND=ollama        # or: lmstudio, openai, anthropic, gemini
```

Edit `job_finder/config.py` to set your profile and target roles:

```python
PROFILE = {
    "name": "Your Name",
    "location": "Your City",      # used as LinkedIn search location
    "years_experience": 5,
    ...
}

SEARCH_KEYWORDS = [
    "software engineer",
    "backend engineer",
    ...
]
```

### 3. Add your resume

Create `resume.txt` in the project root with your resume as plain text. This file is gitignored and never committed.

```
resume.txt   ← paste your resume here
```

The LLM reads your resume to score each job. The more detail you include, the better the scoring.

### 4. Start the server

```bash
./start.sh
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser.

To stop: use the **Shutdown** button in the UI, or run `./stop.sh`.

---

## LLM Backends

| Backend | Cost | Setup |
|---|---|---|
| **Ollama** (default) | Free, local | Install [Ollama](https://ollama.com), run `ollama pull qwen2.5:14b` |
| **LM Studio** | Free, local | Install [LM Studio](https://lmstudio.ai), load a model, start the local server |
| **OpenAI** | Paid | Set `OPENAI_API_KEY` in `.env` |
| **Anthropic** | Paid | Set `ANTHROPIC_API_KEY` in `.env` |
| **Gemini** | Paid / free tier | Set `GEMINI_API_KEY` in `.env` |

Switch backends by setting `LLM_BACKEND` in `.env`. Recommended free models: `qwen2.5:14b` (Ollama) or `mistral-7b` (LM Studio).

---

## Job Sources

| Source | Type | API Key |
|---|---|---|
| LinkedIn | Local (your city) | None |
| Remotive | Remote | None |
| RemoteOK | Remote | None |
| We Work Remotely | Remote | None |
| Himalayas | Remote | None |
| Jobicy | Remote | None |
| Working Nomads | Remote | None |
| Adzuna | Local/global | Free — [developer.adzuna.com](https://developer.adzuna.com) |
| Jooble | Local/global | Free — [jooble.org/api/about](https://jooble.org/api/about) |

Enable or disable sources in `job_finder/config.py`:

```python
SCRAPERS_ENABLED = {
    "linkedin": True,
    "remotive": True,
    "adzuna": False,    # set True and add API key to .env
    ...
}
```

---

## Running the Pipeline

**Via the web UI** — click **Run Pipeline** on the dashboard.

**On a schedule** (runs every 12 hours):

```bash
python run_scheduler.py
```

**Once, from the terminal:**

```bash
python run_pipeline.py
```

---

## Scoring

Each job is scored 0–100 using four weighted dimensions:

| Dimension | Weight | What it measures |
|---|---|---|
| Skills | 40% | Match between job requirements and your resume skills |
| Seniority | 30% | Level fit — too junior or too senior both score lower |
| Growth | 15% | Whether the role represents a career step forward |
| Company | 15% | Company tier and engineering culture signals |

Hard gates (score goes to 0 regardless of dimensions):
- Job is US/Americas-only or requires work authorization you don't have
- Seniority score ≤ 20 (completely wrong level)
- Role requires deep non-technical domain expertise (e.g. trading, law, medicine)
- Work mode mismatch (remote-only candidate, on-site-only role)

Jobs scoring below `min_match_score` (default: 65) are stored but not shown by default.

---

## Configuration Reference

### `job_finder/config.py`

| Field | Description |
|---|---|
| `PROFILE["location"]` | Your city — used as LinkedIn search location |
| `PROFILE["years_experience"]` | Used for seniority scoring context |
| `PROFILE["min_match_score"]` | Minimum score to show on dashboard (0–100) |
| `SEARCH_KEYWORDS` | Job titles to search across all sources |
| `SCRAPERS_ENABLED` | Toggle individual scrapers on/off |
| `SCHEDULE_INTERVAL_HOURS` | How often the scheduler runs (default: 12) |

### `.env`

| Variable | Description |
|---|---|
| `LLM_BACKEND` | `ollama` / `lmstudio` / `openai` / `anthropic` / `gemini` |
| `OLLAMA_MODEL` | Ollama model name (default: `qwen2.5:14b`) |
| `LM_STUDIO_BASE_URL` | LM Studio server URL (default: `http://localhost:1234/v1`) |
| `OPENAI_API_KEY` | OpenAI API key |
| `ANTHROPIC_API_KEY` | Anthropic API key |
| `GEMINI_API_KEY` | Google Gemini API key |
| `SERVER_HOST` | Host to bind the web server (default: `127.0.0.1`) |
| `SERVER_PORT` | Port for the web server (default: `8000`) |
| `MAX_MEMORY_MB` | Soft memory cap for the pipeline process in MB (default: `256`) |

---

## Project Structure

```
job-finder/
├── job_finder/
│   ├── config.py           # profile, keywords, scraper toggles, LLM config
│   ├── matcher.py          # scoring logic and LLM prompt
│   ├── llm_client.py       # multi-backend LLM abstraction
│   ├── pipeline.py         # scraper orchestration
│   ├── scheduler.py        # periodic run loop
│   ├── scrapers/           # one file per job source
│   └── web/
│       ├── app.py          # FastAPI routes
│       └── templates/      # Jinja2 HTML templates
├── resume.txt              # your resume — gitignored, create this yourself
├── .env                    # your config — gitignored, copy from .env.example
├── .env.example            # template for .env
├── requirements.txt
├── run_web.py              # start the web server
├── run_pipeline.py         # run the pipeline once
├── run_scheduler.py        # run the pipeline on a schedule
├── start.sh                # background server launcher
└── stop.sh                 # background server stopper
```

---

## License

MIT
