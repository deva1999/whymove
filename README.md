# WhyMove

**A Telegram agent that doesn't tell you what a token costs — it tells you why it moved, and admits it when nobody can tell.**

Built for the **CoinMarketCap API Hackathon** (DoraHacks), Track 2: AI Agents & Automation. Submission deadline 10 Dec 2026, 07:00 WIB. Full design: [`DESIGN.md`](DESIGN.md).

## What it does

Send the bot a token (`SOL`, `solana`, `kenapa SOL naik?`, `why did PEPE dump?`) and it:

1. Pulls CoinMarketCap data — per-token momentum (1h/24h/7d/30d), 24h volume and its change, market cap & rank, total-market context, BTC dominance, Fear & Greed, trending/attention.
2. Computes deterministic signals in code (token-vs-market delta, volume confirmation, horizon alignment, scope & cause-evidence reads) — arithmetic stays in Python, not in the LLM.
3. Reasons over those signals with Groq `openai/gpt-oss-120b` under hard grounded-generation rules: only the fetched numbers exist, figures cited inline, observation vs inference labelled, forced-choice classification (**volume-backed/thin · token-specific/market-wide/mixed · continuation/spike/reversal-early/drift**), missing data marked not filled, and an explicit **"the data doesn't show a clear cause"** verdict when no corroborating signal exists.
4. Answers bilingually (Indonesian/English, following the user's language), always closing with a not-financial-advice line. **No buy/sell calls, ever.**

Commands: free-form question · `/why <symbol>` · `/movers` (top gainers/losers with the data behind them) · `/start` `/help`.

## AI-use disclosure

This project was designed and built with substantial AI assistance (an AI agent wrote the code and this documentation under human direction). The reasoning layer is an LLM (Groq `openai/gpt-oss-120b`) constrained by the hard rules above; all market data comes from the CoinMarketCap Pro API. Fixture data in `fixtures/` is synthetic and labelled as such. What was built for this hackathon: the bot, the CMC client, the signal computation, and the market-reasoning prompt design. Reused from our own earlier work: the Groq connector access pattern and the grounded-generation prompt discipline (from our Report Polisher app).

## Architecture

```
Telegram (long polling) ── bot.py ──┬── cmc_client.py ── CMC Pro API (live)
                                    │        └─ fixtures/ (fixture mode)
                                    └── reasoner.py ── signals JSON ── Groq gpt-oss-120b
cli.py — CLI test harness (same pipeline, no Telegram needed)
```

- `cmc_client.py` — the only module that talks to CMC. Response cache with TTLs matched to CMC's refresh cadence (quotes 60 s, listings/global 5 min, trending 10 min, fear & greed 15 min, map 24 h), a daily credit-budget ledger (`credit_ledger.json`, soft cap, default 5,000/day), 429 backoff, and graceful degradation when an endpoint is plan-gated (403 → signal marked unavailable, never fabricated).
- `reasoner.py` — signal computation + the §5 hard-rules system prompt.
- `bot.py` — Telegram long polling (no webhook/domain needed), per-user 10 s cooldown.
- `cli.py` — test harness: `python3 cli.py "kenapa BTC naik?"`.

## Setup

**Fixture mode (no keys needed)** — the whole pipeline runs on recorded, CMC-shaped synthetic data:

```bash
CMC_FIXTURE=1 python3 cli.py "kenapa BTC naik?"
CMC_FIXTURE=1 python3 cli.py --movers
```

Fixture mode is also the automatic fallback whenever no CMC key is configured.

**Live mode** needs two credentials, both obtained by the account owner (user hand-steps):

1. **CoinMarketCap API key** — sign up at pro.coinmarketcap.com/signup with Company Name **"DoraHacks"** (Startup tier free during the hackathon). Without a valid key the entry is disqualified.
2. **Telegram bot token** — talk to @BotFather, `/newbot`, copy the token.

Then:

```bash
cp secrets.env.example secrets.env   # fill in CMC_API_KEY and TELEGRAM_BOT_TOKEN
chmod 600 secrets.env
python3 bot.py                       # long polling starts
```

`secrets.env` is gitignored; keys are never committed, printed, or logged.

## Status

Live and user-tested. The bot runs against the live CoinMarketCap Pro API (campaign Startup key, verified 28 Nov 2026) with live Groq reasoning, and answers real questions on Telegram as **@WhyMoveCryptoBot** — try `/why BTC` or `/movers`. Fixture mode (`CMC_FIXTURE=1`) still runs the identical pipeline with no keys, for development and judging. Full history in `BUILD-LOG.md`; recorded runs in `test-runs/`.

## Licence / notes

Prizes for this hackathon are CMC API plan grants, not cash. Fixture values are invented for development and are not market data.
