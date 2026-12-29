# DeepCite

Ask a question. Get a report where every claim is tied to an exact quote from its source, and claims without proof are marked.

**[Try the live demo](https://deepcite-eight.vercel.app)**. It shows an example report, written by hand with real quotes.

![Sample report in DeepCite](docs/screenshot.png)

*The screenshot shows the built-in sample. It was written by hand, with real quotes, to show the format.*

## How it works

```mermaid
flowchart LR
    A[Plan] --> B[Search] --> C[Read pages] --> D[Collect quotes]
    D --> E[Write claims] --> F{Check claims}
    F -->|supported| G[Report]
    F -->|no support, once only| B
    F -->|still no support| H[No proof found] --> G
```

1. A model suggests quotes. **Plain code checks that each quote appears word for word in the page.** Invented quotes are thrown out.
2. A second model writes claims from the surviving quotes only.
3. A strict check decides whether each quote really states its claim.
4. Claims with no support get one more search. If that fails, they stay in the report, marked "No proof found".
5. The writer may mark up to 2 key points. Only key points with "Proof found" appear in the short answer. If none qualify, the page says so instead of guessing.

The report shows how many points have proof, for example "3 of 5 points have proof". Partly proven points do not count. Proof means the source says it, not that it is true.

## Tech

- **Backend:** Python 3.13, FastAPI, LangGraph, server-sent events
- **Frontend:** Next.js 16, React 19, TypeScript
- **AI:** any provider with an OpenAI-style API. The defaults are for Groq
- **Search:** Tavily

## Run it

You need Python 3.13 and Node.js 20.19 or newer. Without keys, the site still shows the sample report.

Backend:

```bash
cd backend
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp -n .env.example .env
.venv/bin/uvicorn app.main:app --reload
```

Frontend, in a second terminal:

```bash
cd frontend
npm ci
cp -n .env.example .env.local
npm run dev
```

Open http://localhost:3000.

### Settings (`backend/.env`)

| Name | Needed | What it does |
|---|---|---|
| `LLM_API_KEY` | yes | Key from your AI provider. `GROQ_API_KEY` also works |
| `TAVILY_API_KEY` | yes | Key for web search |
| `LLM_BASE_URL` | no | Provider address. Default: Groq |
| `LLM_FAST_MODEL`, `LLM_STRONG_MODEL` | no | Models for collecting, and for writing and checking |
| `LLM_REASONING_EFFORT` | no | Leave empty if your provider rejects it |
| `LLM_TOKENS_PER_MINUTE`, `LLM_REQUESTS_PER_MINUTE` | no | Your provider's limits, per model |
| `ALLOWED_ORIGINS` | in production | Websites that may call the API |
| `CLIENT_IP_HEADER` | in production | Header with the real visitor IP. `render.yaml` sets it |
| `RUNS_PER_IP_PER_HOUR`, `RUNS_PER_DAY` | no | Public limits. Defaults: 3 and 15 |

## Test it

No keys needed. Tests replace the AI provider and the web with stand-ins.

```bash
cd backend && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/pytest -q
```

```bash
cd frontend && npm run lint && npm run typecheck && npm test && npm run build
```

## Deploy it

**Website on Vercel (no keys needed).** It runs in demo mode with the hand-written example report.

1. Go to [Vercel](https://vercel.com/new) and import this repo.
2. Set **Root Directory** to `frontend`.
3. Leave Environment Variables empty and click **Deploy**.

**Add live research on Render later.**

1. On [Render](https://render.com), choose **New**, then **Blueprint**, and select this repo (Render reads `render.yaml` for `deepcite-api`).
2. Enter `LLM_API_KEY` and `TAVILY_API_KEY`, and set `ALLOWED_ORIGINS` to your Vercel website address (no trailing slash).
3. On Vercel, add `NEXT_PUBLIC_API_BASE_URL` set to your Render `deepcite-api` address, and redeploy.
4. Open `/health` on the Render address, then ask one question on your Vercel site.

## Security

- Only public web pages can be fetched. Private networks, odd ports and unsafe redirects are blocked, and connections are pinned to the checked IP address.
- Runs are limited per visitor and per day. One run works at a time, and two can wait.
- Only the sites you list may call the API from a browser.
- API keys stay on the server.

## Known limits

- The verifier has not been measured against human labels yet. AI output can be wrong.
- Pages that need JavaScript, a login or a PDF reader fall back to the search snippet, which is labelled.
- Limits reset when the server restarts. Free Render servers sleep when idle and take about a minute to wake.

Design choices and their costs are in [docs/DESIGN.md](docs/DESIGN.md).

## Credits

The idea started from an open-source multi-agent research project. All code here was written from scratch, with AI coding tools.

[MIT License](LICENSE)
