# Talent Market Scout Agent

An evidence-backed, non-commercial hiring research prototype. Given a role and location, it clarifies ambiguity, plans an Adzuna search, fetches and deduplicates postings, classifies relevance and skills with Gemini, and generates validated JSON and Markdown briefs.

## Quick start (Python 3.12, Windows PowerShell)

```powershell
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `GOOGLE_API_KEY`, `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` in `.env`. The Gemini model is configurable; the default is `gemini-3.5-flash-lite`. Never commit credentials.

```powershell
python -m pip check
python -m pytest -q
python -m streamlit run app.py
```

Alternatively, run the CLI:

```powershell
python main.py "Data Analyst, Bangalore" --out samples/clear
python main.py "Engineer, Texas" --out samples/ambiguous
```

For the second run, answer the questions interactively, e.g. software engineer, Austin, mid-level. Use `--approve` to demonstrate the optional plan review. Each run writes `brief.json`, `brief.md`, and `questions.json`. Do not submit an empty/failed report as a successful sample. Sample outputs are generated locally with live credentials, not bundled as invented examples.

## Architecture

```mermaid
flowchart TD
  A[Initialize] --> B[Interpret request]
  B -->|Ambiguous| C[Interrupt: clarify]
  C --> B
  B -->|Clear| D[Plan search]
  B -->|Unresolved or failed| I[Report]
  D -->|Optional| E[Interrupt: approve plan]
  D --> F[Fetch via bound jobs tool]
  E -->|Approved| F
  E -->|Cancelled| I
  F --> G[Parallel LLM analysis via Send]
  G --> H[Evaluate coverage]
  F -->|No new postings| H
  H -->|Too few, retry less than 2| J[Expand date window and target]
  J --> F
  H -->|Enough or exhausted| I
  I --> K[JSON and Markdown]
```

`scout/models.py` defines typed graph state and Pydantic schemas. `scout/graph.py` implements nodes, routing, model tool binding and checkpointer. `scout/jobs.py` performs bounded read-only HTTP calls. `scout/core.py` implements deterministic metrics and rendering. `app.py` is the UI and `main.py` is the CLI.

State fields: `request` original text; `intake` normalized parameters; `questions`, `qa`, `clarification_rounds` clarification history; `plan`, `retries`, `search_log` retrieval state; `postings` deduplicated records; `assessed` per-ID relevance and verified skills (merged reducer); `batch` worker input; `batch_warnings` merged worker errors; `errors`, `assumptions`, `blocked` safety and provenance; `approval`, `remember`, `user_id`, `profile` user settings; `brief` validated output.

The graph uses `interrupt()` and `Command(resume=...)` with the same thread ID and in-memory checkpointer. The optional plan approval is separate from clarification. Parallel Send workers classify small batches and merge by ID; only newly retrieved postings are classified after a search expansion. The model is bound to the actual search tool; arguments must match the approved plan. A direct, logged fallback is used if tool call validation fails twice.

## Metrics and limitations

- Relevant unique count is sample size, not a market census. Search expands at most twice if fewer than 30 relevant postings (or the smaller target). Search windows are capped at 90 days; per-search sample at 250. Data coverage and API quotas vary.
- Salary uses non-predicted, comparable annual local-currency values; midpoint if both bounds exist, otherwise the single bound. Median and inclusive quartiles are calculated over at least four usable values. Missing, reversed, explicitly nonannual, estimated and unknown-status salaries are excluded; no assumed FX rates. Disclosure metric means usable disclosed salary fields, not all textual mentions.
- Skills are counted once per relevant posting; aliases are normalized and AI suggestions must appear in posting text. Truncated snippets and LLM classification can miss skills or misclassify jobs.
- Confidence: High at least 30 supporting ads and 50% coverage; Medium at least 10; Low otherwise. Errors lower confidence. These are transparent heuristics, not statistical confidence intervals.
- Outlook uses sampled employer competition and posting recency; candidate supply and time-to-hire are not available, so it is provisional. No favourable outlook is inferred merely from low posting counts.
- In-memory checkpoints and optional LangGraph Store remember currency across runs in the same browser session, not across restarts. A durable authenticated store is future work.
- Rate limits, malformed LLM results, network failures and insufficient data are recorded. Failed batches are excluded rather than fabricating results. Running live incurs API calls; check your quota and cost.

Data source: [The Adzuna API](https://www.adzuna.co.uk/). This prototype is for personal research/evaluation; review [API terms](https://developer.adzuna.com/docs/terms_of_service) before publication or commercial use. No job descriptions are included in exported reports.

## Deployment (optional)

Push the repository to GitHub, then use Streamlit Community Cloud with `app.py` as entrypoint, Python 3.12, and server-side secrets matching `.env.example`. Verify API access and pause/resume on the deployed app; protect against uncontrolled public usage and monitor quota. Do not expose a paid API key to arbitrary users; restrict access or use evaluator-provided credentials if appropriate. Deployment is not verified until you open the actual link.
