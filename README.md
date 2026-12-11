# Agentify — turn any website into an open agentic website

**For the Cognizant Open Agentic Web Challenge** ($10,000 cash + Mozilla Otari credits, Devpost, deadline **11 Jan 2027 16:00 UTC / 23:00 WIB**). Open source (MIT). No submission, registration, or payment is done from here — the owner handles Devpost + video.

## What it is

One small building block that covers **two** of the challenge's tracks at once:

1. **Agentify a website** — a drop-in component: a conforming agent-network manifest, a browser runtime, and a callable actions API. The demo site is a tiny coffee shop ("Kopi Kita") any agent can discover and order from.
2. **Help agents find / trust each other** — a Trust Checker that fetches another site's `agent-network.json` (falling back to `/.well-known/agent.json`), validates it, and scores it **0–100** with a grade and per-check pass/fail. Same scoring in the browser (`runtime.js`) and on the server (`server.py`), so results agree.

## What an agent gets

| Piece | URL | Purpose |
|---|---|---|
| Network manifest | `/agent-network.json` | Agents, actions, endpoints, owner, runtime — the conforming `.json` file the challenge requires |
| Discovery | `/.well-known/agent.json` | Lightweight discovery pointer |
| Agent-readable summary | `/llms.txt` | What the site is + how to call it |
| Browser runtime | `/runtime.js` | Runs the agent network in the browser: `Agentify.load()`, `Agentify.invoke()`, `Agentify.chat()`, `Agentify.checkTrust()` |
| Actions API | `GET /api/actions`, `POST /api/invoke` | Machine-callable actions |
| Trust API | `GET /api/trust?url=https://…` | Server-side trust check (no CORS limit) |

### Actions (demo shop — no payment, no real fulfilment)

- `search_products(query)` · `get_product(id)` · `get_store_info()` · `create_order(items)` (in-memory demo order only) · `check_trust(url)`

### Trust score (10 checks, weighted, 0–100)

Reachable 10 · valid JSON 10 · name + description 10 · version 5 · has agents 15 · actions documented 10 · HTTPS (or localhost) 10 · owner/contact 10 · runtime file 10 · discovery files 10. Grades: A ≥90, B ≥75, C ≥60, D ≥40, F below.

### LLM config (optional, BYO)

The homepage has an LLM settings panel. Endpoint + key are stored **only in the visitor's browser localStorage** and sent only to the endpoint they typed — never to this server. With nothing configured, the Shopkeeper runs on local rules, so the demo works with zero setup and zero cost.

## How to run

Zero dependencies — Python 3.10+ standard library only. No `pip install`, no build step, no keys.

```bash
python3 server.py                 # http://127.0.0.1:8000
python3 server.py --port 8080     # another port
```

Static hosting also works (e.g. GitHub Pages — deploy the `site/` folder): the homepage, manifest, and runtime all run client-side; only `POST /api/invoke` and `GET /api/trust` need the Python server, and `runtime.js` falls back to its built-in local catalogue when the API is absent.

## Demo steps (under 2 minutes — matches the video requirement)

1. Open http://127.0.0.1:8000 — the Shopkeeper greets you.
2. Chat: `menu apa saja?` → product list. `jam berapa buka?` → store info. `pesan es kopi susu` → demo order `DEMO-1000`, total Rp18.000, "no payment".
3. Trust Checker: leave the URL as this site, click **Cek trust** → score **100/100, grade A** (or run `python3 cli.py check http://127.0.0.1:8000`).
4. Agent-to-agent: `curl -X POST localhost:8000/api/invoke -H 'Content-Type: application/json' -d '{"action":"search_products","input":{"query":"kopi"}}'` → JSON products.
5. Trust-check any other site: `GET /api/trust?url=https://other-agentic-site.example` (or paste its URL in the homepage checker).

## CLI

```bash
python3 cli.py check https://example.com          # human-readable score
python3 cli.py check https://example.com --json   # machine-readable; exit 1 if score < 60
python3 cli.py serve --port 8000                  # same as server.py
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```

Covers: manifest validity + self-score ≥90, all demo actions (incl. error paths), and a live server smoke test (homepage, discovery files, invoke API, trust API checking itself, bad-URL rejection).

## Files

```
site/
  index.html              homepage + chat + trust checker + LLM config UI
  runtime.js              browser runtime (load/invoke/chat/checkTrust, offline fallback)
  agent-network.json      conforming agent-network manifest
  .well-known/agent.json  discovery manifest
  llms.txt                agent-readable summary
  styles.css
server.py                 stdlib-only server + actions + trust scoring + APIs
cli.py                    `check` (trust score) and `serve`
tests/test_agentify.py     unittest suite
```

## Deploying for Devpost (owner's steps — NOT done here)

1. Push this repo to GitHub (public).
2. Publish `site/` (GitHub Pages / any static host) so the site URL is public; optionally run `server.py` on a VPS for the live `/api/*` endpoints.
3. Register on Devpost, submit the public site URL + description + screenshots + a <2 min YouTube video of **you** demoing it in a browser (AI narration not allowed).

## Limits (honest)

- Demo data only: 6 products, in-memory orders that vanish on restart, no payment, no auth.
- The trust score checks *structure and discoverability*, not real-world reputation — a well-formed manifest from a malicious site can still score high. It is a discovery aid, not a safety guarantee.
- `GET /api/trust` fetches an arbitrary URL server-side; don't expose it publicly without a rate limit / allowlist — for the demo it is local-only by default (`127.0.0.1`).
- The `spec_version: 0.1.0` manifest follows the challenge's published MVP shape as described on Devpost; if the official spec repo's field names differ in detail, adjust `site/agent-network.json` to match before submitting.
