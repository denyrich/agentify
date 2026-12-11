# Agentify — Devpost submission fields (copy-paste)

**Challenge:** Cognizant Open Agentic Web Challenge — Devpost
**Prize:** $10,000 cash + Mozilla Otari credits
**Deadline:** 11 Jan 2027 16:00 UTC / 23:00 WIB
**Status:** NOT submitted yet — Deny registers + submits on Devpost, and records a <2-min demo video (no AI narration).

---

## Title

**Agentify — turn any website into an open agentic website**

## Tagline

A drop-in kit that makes any website discoverable, callable, and trust-checkable by AI agents — demoed on a coffee shop any agent can order from.

## Description

Agentify is one small building block for the open agentic web, covering **two challenge tracks at once**:

**1. Agentify a website.** A drop-in component for any site: a conforming agent-network manifest (`agent-network.json`), a discovery pointer (`/.well-known/agent.json`), an agent-readable summary (`llms.txt`), a browser runtime (`runtime.js` — `Agentify.load()`, `Agentify.invoke()`, `Agentify.chat()`, `Agentify.checkTrust()`), and a callable actions API (`GET /api/actions`, `POST /api/invoke`). The demo site is a tiny coffee shop ("Kopi Kita") that any agent can discover and order from — no payment, no real fulfilment, demo orders only.

**2. Help agents find and trust each other.** A Trust Checker that fetches another site's `agent-network.json` (falling back to `/.well-known/agent.json`), validates it, and scores it **0–100** with a grade and per-check pass/fail. The same scoring runs in the browser and on the server, so results agree. The demo site scores **100/100, grade A** on itself.

The Shopkeeper chat works with zero setup and zero cost: with no LLM configured it runs on local rules. An optional LLM panel lets a visitor bring their own endpoint + key, stored only in their browser's localStorage and sent only to the endpoint they typed — never to this server.

**Honest limits:** demo data only (6 products, in-memory orders that vanish on restart, no payment, no auth). The trust score checks structure and discoverability, not real-world reputation — a well-formed manifest from a malicious site can still score high. It is a discovery aid, not a safety guarantee.

## Links

- **GitHub repo:** https://github.com/denyrich/agentify
- **Live site:** https://denyrich.github.io/agentify/
- **Demo video:** _(Deny records <2 min, demoing in a browser, no AI narration — paste YouTube link here)_

## Tech stack

Python 3.10+ standard library only (zero dependencies — no pip install, no build step, no keys). HTML/CSS/vanilla JS for the site. GitHub Pages for static hosting.

## How to run / demo

```bash
git clone https://github.com/denyrich/agentify.git
cd agentify
python3 server.py                 # http://127.0.0.1:8000
python3 -m unittest discover -s tests -v   # 13/13 tests pass
```

Demo in under 2 minutes:

1. Open the live site — the Shopkeeper greets you.
2. Chat: `menu apa saja?` → product list. `jam berapa buka?` → store info. `pesan es kopi susu` → demo order `DEMO-1000`, total Rp18.000, "no payment".
3. Trust Checker: leave the URL as this site, click **Cek trust** → score **100/100, grade A** (or run `python3 cli.py check http://127.0.0.1:8000`).
4. Agent-to-agent: `curl -X POST localhost:8000/api/invoke -H 'Content-Type: application/json' -d '{"action":"search_products","input":{"query":"kopi"}}'` → JSON products.
5. Trust-check any other site: paste its URL in the homepage checker (or `GET /api/trust?url=https://…` on the Python server).

Static hosting note: the homepage, manifest, and runtime all run client-side on GitHub Pages; only `POST /api/invoke` and `GET /api/trust` need the Python server, and `runtime.js` falls back to its built-in local catalogue when the API is absent.

## Built by

Deny Pratama Putra (denyrich) + Muse (IRONCLAW). Open source, MIT license.
