# WhyMove — Build with CMC Submission Prep

Prepared: 2026-12-01 (WIB). Submit window target: **8–9 Dec 2026**. Hard deadline: **Wed 9 Dec 2026, 23:59 UTC = Thu 10 Dec 2026, 06:59 WIB**.
Platform: **DoraHacks** — hackathon `coinmarketcap-api-202611` ("Build with CMC: API Hackathon, Round 2"). Track: **AI Agents and Automation**.
Status: **NOT SUBMITTED.** This file is preparation only.

---

## A. Bot health verdict (checked 2026-12-01 ~17:00 WIB)

**Was DEAD, restarted once, now ALIVE in live mode.**

Evidence:
- `bot.pid` recorded PID 24353 (written 28 Nov); `ps` showed that PID no longer exists. `bot-run.log` last activity 28 Nov; `credit_ledger.json` last CMC calls 28 Nov (40 calls / 31 credits that day). The process died with a VM reset, the same failure mode recorded three times in `BUILD-LOG.md` on 28 Nov.
- Restart used the project's own documented method (README "Setup" + BUILD-LOG pattern): detached `setsid nohup python3 bot.py`, live mode (CMC_FIXTURE unset), from `~/workspace/cmc-agent/`. No code was changed.
- The actual bot process is **PID 6679** (`python3 bot.py`); `bot.pid` has been corrected to 6679 (the first write captured the wrapper shell's PID — the exact pitfall BUILD-LOG recorded on 28 Nov).
- Verification ~1 minute after launch: process alive, single thread, sleeping state (normal long-poll wait); stdout/stderr both attached to `bot-run.log`; an ESTABLISHED TCP connection to the egress proxy (the Telegram long-poll route) was open.
- Caveat: the "WhyMove bot polling… (CMC mode: live)" startup line had not yet flushed into `bot-run.log` at check time — Python block-buffers redirected stdout, and every previous run behaved the same way (their startup lines did land in the log over time). Process + connection state are the live evidence; a user-side `/start` message is the final end-to-end confirmation.
- Known recurring risk: the bot dies whenever this VM resets and nothing auto-restarts it. Judging runs 10–25 Dec — see decision D5 below.

## B. Project inventory

Present in `~/workspace/cmc-agent/`:

| Item | State |
|---|---|
| `bot.py` | Telegram long-polling bot (entry point). Handlers: free-form question, `/why`, `/movers`, `/start`, `/help`; 10 s per-user cooldown; output cleaner for Telegram plain text. |
| `cmc_client.py` | Sole CMC API module: TTL cache, daily credit-budget ledger (soft cap 5,000/day), 429 backoff, 403 plan-gate degradation. |
| `reasoner.py` | Deterministic signal computation + grounded-generation prompt (Groq `openai/gpt-oss-120b`), forced-choice classification, inline citations. |
| `cli.py` | CLI harness — judges/devs can run the full pipeline with no Telegram: `python3 cli.py "kenapa BTC naik?"`; fixture mode needs no keys (`CMC_FIXTURE=1`). |
| `README.md` | Complete: what it does, architecture, setup (fixture + live), AI-use disclosure. Note: its "Status" section is stale — it still says live CMC integration is pending the key; the key landed 28 Nov and live mode is proven (BUILD-LOG). Refresh before publishing the repo. |
| `DESIGN.md` | Full design doc incl. example conversations, CMC API surface, demo-video shot list (§7) and the DoraHacks field list (§7). |
| `BUILD-LOG.md` | Full build history incl. live verification results (28 Nov: live BTC answers with real figures, user-tested twice). |
| `fixtures/scenarios.json` | Synthetic CMC-shaped fixture data (labelled synthetic). |
| `test-runs/` | Three recorded scenario outputs (fixture-mode pipeline runs). |
| `bot-raw.log` | Raw (pre-clean) live answers from 28 Nov — includes the user-tested BTC −4.07% / Fear & Greed 9 answer. Good raw material for "evidence of a real API call". |
| `secrets.env` | Both credentials installed (CMC API key verified live against `/v1/key/info` on 28 Nov: Startup grant, 15,000 credits/month; Telegram token verified via `getMe` = @WhyMoveCryptoBot). Mode 0600, gitignored. Values are never printed in any project doc. |
| Live demo | The bot itself: **@WhyMoveCryptoBot** on Telegram (t.me/WhyMoveCryptoBot) — running again as of this prep (see §A). |

Missing / to fix before submission:

1. **Public GitHub repo — MISSING (hard requirement).** The workspace is not even a git repository yet (`git status`: not a repository; no remote). Must be created, made public, and pushed.
2. **⚠️ `.gitignore` gap — fix before any push.** `.gitignore` covers `secrets.env`, `credit_ledger.json`, `__pycache__/`, `*.pyc` — but **not** `bot-run.log`, `bot-raw.log`, or `bot.pid`. `bot-run.log` contains an old Telegram poll-error line whose URL embeds the bot token (BUILD-LOG notes this). Pushing without extending `.gitignore` would publish the token. Add `*.log` and `bot.pid` first, and verify with `git status` before the first commit.
3. **Demo video — MISSING (effectively required).** The official page allows "a working demo, a deployed link, or a screen recording", but the mandatory X post must link a **demo video**, so a video is needed in practice. Shot list already exists in `DESIGN.md` §7 (planned shoot: Sun 6 Dec, ≤ ~2–3 min).
4. **X/Twitter post — MISSING (hard requirement).** Must link the DoraHacks submission + the demo video and carry **#BuildwithCMC**; its URL is pasted into the submission form. Order matters: BUIDL draft first (to get its URL) → X post → paste X URL into the form → submit.
5. **DoraHacks BUIDL / submission — NOT CREATED.** No BUIDL draft recorded locally.
6. **DoraHacks hackathon registration — status unverified.** Registration asks for the email on the CoinMarketCap account and it must match the CMC account. Nothing local records whether registration was completed; verify in the DoraHacks account before the submit window (the CMC key itself was created via the campaign route — Company Name "DoraHacks" — and verified live).
7. **Screenshots / logo — none.** Not required by the official list, but a couple of chat screenshots would strengthen the DoraHacks page (Presentation = 10 pts). Beb's 28 Nov live-test screenshots exist in the chat record, not in the workspace.
8. **README status refresh** (see table above) and a captured **sample API request/response** in the repo or BUIDL page for the "visible evidence of a real API call" requirement (raw material exists in `bot-raw.log` + `test-runs/`; a clean capture can be produced with `cli.py` during the submit window).

## C. Program submission requirements (refreshed 2026-12-01)

Sources: CMC's official page `coinmarketcap.com/api/resources/api-hackathon-2026-11/` (crawled 2026-12-01) and the DoraHacks hackathon page `dorahacks.io/hackathon/coinmarketcap-api-202611/detail` — the two agree word-for-word on the requirements.

**Required in every submission:**
1. A **public GitHub repository** (public, not private, so judges can open and review the code).
2. A **working demo, a deployed link, or a screen recording** of it running.
3. An **X/Twitter post** linking to the DoraHacks submission and the demo video, with hashtag **#BuildwithCMC** — the post URL is pasted into the submission form (marked required).
4. The **CMC API endpoints used, named explicitly**.
5. **Visible evidence of a real API call**: code and response.
6. A **short note on what the API made possible and where it got in the way**.
7. **One track selected** (ours: AI Agents and Automation).

**Timeline:** submissions opened 18 Nov 2026, 00:00 UTC; **close Wed 9 Dec 2026, 23:59 UTC** (= Thu 10 Dec, 06:59 WIB — matches the locally recorded "10 Dec 07:00 WIB"). Judging 10–25 Dec; results 30 Dec 2026.

**Judging (per track, /100):** Does it work 30 · Usefulness to a real person 25 · Interesting use of the API 20 · Code quality and documentation 15 · Presentation 10.

**Rules that bite us:**
- Use your own key, issued through the campaign signup. **Do not commit keys to the public repo** — they will ask you to rotate it and it counts against code quality (see the `.gitignore` warning in §B).
- Work must be original and built for this hackathon; AI coding assistants are explicitly fine and need not be declared (our README declares AI assistance anyway).
- Event API access (free Startup tier) ends when submissions close and reverts to Basic; the bot's live demo during judging therefore runs on Basic-tier credits — the client's cache + daily budget ledger are built for exactly this.
- Prizes are API grants, not cash: Top 3 = a year of API access (Professional/Growth/Startup), Top 10 = plushie, Top 30 = keyboard, every participant = free Startup tier for the event. Indonesia is **not** on the swag shipping-exclusion list.
- Registration for the hackathon on DoraHacks asks for the CoinMarketCap account email; it must match the CMC account (not necessarily the DoraHacks account email).

## D. Draft submission copy (ready for the submit window)

### Project name
WhyMove

### Tagline (one line)
A Telegram agent that doesn't tell you what a token costs — it tells you why it moved, and admits it when nobody can tell.

### Track
AI Agents and Automation

### Description (DoraHacks BUIDL body — paste-ready)

> **WhyMove** is a Telegram bot that answers the question every crypto holder actually asks — *"why did this coin just move?"* — using only CoinMarketCap data, with its reasoning shown.
>
> Send the bot a token in plain language (`SOL`, `solana`, `kenapa SOL naik?`, `why did PEPE dump?`) or use `/why <symbol>`. It also answers `/movers` with the day's top gainers and losers, each with the data behind the move. Replies follow the user's language (Indonesian/English). It never gives buy/sell calls, and every answer closes with a not-financial-advice line.
>
> **How it works**
> 1. **Fetch (CoinMarketCap Pro API).** Per-token momentum (1h/24h/7d/30d % changes), 24h volume and its change, market cap and rank; plus market context — total market cap change, BTC dominance (today vs yesterday), the Fear & Greed index, and trending/gainers-losers data.
> 2. **Compute (deterministic, in code — not in the LLM).** Token-vs-market delta, volume confirmation, horizon alignment, and scope/cause-evidence reads are calculated in Python and passed to the model as a signals JSON.
> 3. **Reason (LLM under hard grounded-generation rules).** Groq `openai/gpt-oss-120b` may only use the fetched numbers, must cite figures inline, must label observation vs inference, must commit to a forced-choice classification — **volume-backed/thin · token-specific/market-wide/mixed · continuation/spike/reversal-early/drift** — must mark missing data instead of filling it, and must say **"the data doesn't show a clear cause"** when no corroborating signal exists.
> 4. **Answer.** A short bilingual explanation a non-trader can follow, with the classification up top.
>
> **How a judge uses it:** open **@WhyMoveCryptoBot** on Telegram, press `/start`, then ask `why did BTC dump?` or send `/movers`. No install, no account. Developers can also run the identical pipeline from the CLI in the repo — including a fixture mode that needs no API keys at all.
>
> **Engineering for a real API budget:** the CMC client caches responses with TTLs matched to CMC's refresh cadence (quotes 60 s, listings/global 5 min, trending 10 min, Fear & Greed 15 min, symbol map 24 h), keeps a daily credit-budget ledger with a soft cap, backs off on 429s, and degrades gracefully when an endpoint is plan-gated (403 → that signal is marked unavailable, never fabricated).

### CMC API endpoints used (named explicitly, as required)
- `GET /v3/cryptocurrency/quotes/latest` — per-token quotes & momentum
- `GET /v3/cryptocurrency/listings/latest` — listings for movers/context
- `GET /v1/cryptocurrency/map` — symbol → coin resolution
- `GET /v1/global-metrics/quotes/latest` — total market cap change, BTC dominance
- `GET /v3/fear-and-greed/latest` — Fear & Greed index
- `GET /v1/cryptocurrency/trending/gainers-losers` — top movers
- `GET /v1/cryptocurrency/trending/latest` — trending/attention

### Evidence of a real API call
[FILL at submit time: paste one captured live exchange — e.g. a `cli.py "why did BTC dump?"` run from the submit window showing the classification + cited live figures, or the recorded 28 Nov live answer (BTC −4.07% over 24h, volume +28.02%, Fear & Greed 9 "Extreme fear", classification volume-backed / market-wide / continuation). Raw captures are in the project workspace (`bot-raw.log`, `test-runs/`); the code side is `cmc_client.py`.]

### What the API made possible / where it got in the way (required note — draft)
> **Made possible:** one key and one consistent data model covered everything the reasoning layer needs — per-token momentum, market-wide context, sentiment (Fear & Greed) and attention (trending) — so the bot can separate "this token moved" from "the whole market moved" without stitching together multiple providers. The symbol map made free-form user input ("that dog coin") resolvable to a canonical coin.
>
> **Got in the way:** live response shapes differed from the documented/fixture shapes in ways that only appeared against the real API (quotes/latest v3 returns data as a list, with per-currency quote objects also as lists; Fear & Greed v3 can return a one-element list) — the first live integration needed several normalisation fixes. Some endpoint families are plan-gated and answer 403 on lower tiers; the client treats those as "signal unavailable" rather than failing, but it means answer completeness depends on plan tier. Credit accounting is monthly while a bot's appetite is daily, so we added our own daily budget ledger on top.

### Tech stack
Python 3 (stdlib + `requests`) · CoinMarketCap Pro API · Groq `openai/gpt-oss-120b` (reasoning layer) · Telegram Bot API (long polling, no webhook) · No database — in-memory cache + a JSON credit ledger.

### Links
- Live demo (Telegram bot): https://t.me/WhyMoveCryptoBot
- GitHub repository: [FILL — public repo URL, see §B item 1]
- Demo video: [FILL — video URL, see §B item 3]
- X post (#BuildwithCMC): [FILL — post URL; created during the submit window, then pasted into the DoraHacks form]
- DoraHacks BUIDL: [FILL — BUIDL URL once the draft exists; this URL goes into the X post]

### AI-use disclosure (already in README, keep in BUIDL)
This project was designed and built with substantial AI assistance (an AI agent wrote the code and documentation under human direction). The reasoning layer is an LLM constrained by the hard rules above; all market data comes from the CoinMarketCap Pro API. Fixture data is synthetic and labelled as such.

---

## Decisions / user hand-steps needed before 8 Dec

- **D1 — GitHub repo:** create the public repository (account + repo name are the user's call; the workspace is not yet a git repo). Before the first push: extend `.gitignore` with `*.log` and `bot.pid` (§B item 2) and refresh the README status section.
- **D2 — DoraHacks registration check:** confirm the hackathon registration exists and that the CMC account email on it matches the CMC account (the campaign key's account). If registration is missing, it must be done from the user's DoraHacks account.
- **D3 — Demo video:** record per the `DESIGN.md` §7 shot list (planned Sun 6 Dec) and choose its host/link.
- **D4 — X post:** the #BuildwithCMC post is from the user's X account, during the submit window, after the BUIDL draft URL exists.
- **D5 — Demo liveness during judging (10–25 Dec):** the bot currently lives on this VM and dies on VM reset (it was found dead in this prep). Decide: keep it here and accept restart-on-notice, or move it to the previously considered always-on hosting (Altare Always Free was the candidate in earlier planning) before submissions close.
