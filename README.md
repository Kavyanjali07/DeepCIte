# DeepCite

Ask a question. Get a report where every claim is tied to an exact quote from its source, and claims without proof are marked.

![Sample report in DeepCite](docs/screenshot.png)

*The screenshot shows the built-in sample. It was written by hand, with real quotes, to show the format.*

## How it works

```mermaid
flowchart LR
    A[Plan] --> B[Search] --> C[Read pages] --> D[Collect quotes]
    D --> E[Write claims] --> F{Check claims}
    F -->|supported| G[Report]
    F -->|no support, once only| B
    F -->|still no support| H[Marked unverified] --> G
```

1. A model suggests quotes. **Plain code checks that each quote appears word for word in the page.** Invented quotes are thrown out.
2. A second model writes claims from the surviving quotes only.
3. A strict check decides whether each quote really states its claim.
4. Claims with no support get one more search. If that fails, they stay in the report, marked "Unverified".

The score is supported claims divided by all claims. "Supported" means the source says it, not that it is true.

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
cd backend && .venv/bin/ruff check . && .venv/bin/pytest -q
```

```bash
cd frontend && npm run lint && npm run typecheck && npm test && npm run build
```

## Deploy it

Both parts run on [Render](https://render.com).

**Website only.** It shows the sample report and needs no keys. Choose New, then Static Site, select this repo and set:

| Setting | Value |
|---|---|
| Root Directory | leave empty |
| Build Command | `cd frontend && npm ci && npm run build` |
| Publish Directory | `frontend/out` |
| Environment variable | `NODE_VERSION` = `22` |

**Add live research later.**

1. Choose New, then Web Service, and select this repo. Use the `deepcite-api` settings in `render.yaml`. Enter `LLM_API_KEY` and `TAVILY_API_KEY`, and set `ALLOWED_ORIGINS` to the website address.
2. On the website, set `NEXT_PUBLIC_API_BASE_URL` to the `deepcite-api` address and deploy it again.
3. Open `/health` on the `deepcite-api` address, then ask one question on the website.

To create both at once, choose New, then Blueprint. Render reads `render.yaml`.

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
