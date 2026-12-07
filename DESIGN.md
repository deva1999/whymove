# WhyMove — CMC API Hackathon Entry Design (Track 2: AI Agents & Automation)

> Status: DESIGN ONLY — no code, no signups, no submissions yet.
> Hackathon: CoinMarketCap API Hackathon on DoraHacks. Submission deadline **10 Dec 2026, 07:00 WIB** (9 Dec 23:59 UTC). Winners announced 17 Dec 2026.
> Prizes are 12-month CMC API plan grants for the top 3 — **not cash**. Field at last check: 39 builds / 204 hackers.

---

## Ringkasan (Bahasa Indonesia)

**WhyMove** adalah bot Telegram yang menjawab pertanyaan *"kenapa token ini naik/turun?"* — bukan sekadar menampilkan harga. Kamu kirim nama token (mis. `SOL` atau `kenapa SOL naik?`), bot mengambil data CoinMarketCap (perubahan harga 1 jam/24 jam/7 hari, perubahan volume, kapitalisasi pasar, peringkat, kondisi pasar global, dan daftar trending), lalu **menalar** dari sinyal-sinyal itu: apakah gerakannya didukung volume atau tipis, apakah ini gerakan khas token itu sendiri atau seluruh pasar ikut bergerak, apakah ini kelanjutan momentum atau lonjakan sesaat. Jawabannya bahasa santai (Indonesia atau Inggris, mengikuti bahasa penanya), angkanya dikutip apa adanya dari data, dan kalau datanya memang tidak menunjukkan sebab yang jelas, bot **mengaku terus terang** — tidak mengarang cerita.

Otak penalarnya memakai Groq `openai/gpt-oss-120b` (otak yang sama dengan Report Polisher kita), dengan aturan keras yang sama: dilarang mengarang fakta, bedakan pengamatan vs kesimpulan, dan ini alat analisis — **bukan penasihat keuangan**, tidak ada saran beli/jual.

**Dua langkah tangan Beb yang jadi penentu jalan (kritis, hari pertama):**
1. **Daftar kunci API CMC** di pro.coinmarketcap.com/signup, kolom Company Name diisi **"DoraHacks"** → tier Startup gratis selama hackathon. Tanpa kunci valid = diskualifikasi.
2. **Buat bot Telegram lewat BotFather** (`/newbot`) untuk mendapatkan token bot. Satu langkah kecil, ±2 menit.

Selama kunci belum ada, pembangunan tetap jalan penuh memakai **mode fixture** (data contoh terekam yang bentuknya persis seperti respons API asli), jadi tidak ada waktu terbuang menunggu.

---

## 1. Concept

**Working name: WhyMove** (Telegram bot). Name alternates if the handle is taken: `WhyPumpBot` (too narrow — implies up-moves only), `MoveDetective`, `KenapaGerakBot` (Indonesian flavour; charming but may narrow the judging audience). Recommendation: **WhyMove** — covers pumps *and* dumps, one word, self-explanatory.

**One-liner:** *A Telegram agent that doesn't tell you what a token costs — it tells you why it moved, and admits it when nobody can tell.*

**Why this fits Track 2 exactly.** The track rule is that the agent must *reason* with CMC data, not fetch-and-repeat; the official example is a Telegram bot explaining why a token moved. WhyMove is that example, built seriously:

- A price bot repeats one number. WhyMove **triangulates at least four independent CMC signal families** (token momentum, token volume, market-wide context, attention/trending) and only then speaks.
- Its core output is a **judgement with structure**: move classification (volume-backed vs thin, token-specific vs market-wide, continuation vs spike), evidence cited inline, and an explicit confidence/honesty line.
- It is bilingual (Indonesian / English, following the user's language) — a real differentiator for a global judging panel and for our own first user.

**Interfaces (v1):**
- Free-form message: a symbol (`SOL`), a name (`solana`), or a natural question in ID/EN (`kenapa SOL naik?`, `why did PEPE dump?`).
- `/why <symbol>` — explicit form of the same thing.
- `/movers` — top gainers & losers (24h) among the top-100 by market cap, each with a one-line reasoned read, not just percentages.
- `/start`, `/help` — what the bot can and cannot do (including the not-financial-advice line).

---

## 2. Example conversations

*All figures below are illustrative sketches of the answer shape, not real market data.*

### Example A — token-specific, volume-backed move (the happy path)

> **User:** kenapa SOL naik?
>
> **Data fetched:** `quotes/latest` for SOL → price $212.40, **+3.1% (1h), +18.2% (24h), +24.6% (7d)**, 24h volume **+64%** vs prior period, rank #5. `global-metrics` → total market cap **+2.1% (24h)**, BTC dominance **−0.4 pts**. `trending/latest` → SOL at **#2**. Fear & Greed: 74 (Greed).
>
> **Agent's reasoned answer (sketch):**
> "SOL lagi naik **+18,2% dalam 24 jam** (harga $212,40), dan ini kelihatannya gerakan SOL sendiri, bukan pasar yang narik: total pasar cuma naik +2,1% di periode yang sama, dan dominasi BTC malah turun 0,4 poin — uang lagi geser ke altcoin.
> Yang bikin gerakan ini meyakinkan: **volume ikut meledak +64%**. Kenaikan harga yang diiringi volume biasanya bukan gerakan tipis yang gampang balik. SOL juga lagi #2 di daftar trending CMC, jadi perhatian pasar memang lagi ke sini.
> Catatan jujurnya: dari data harga & volume saja, aku nggak bisa nunjuk satu berita/penyebab tunggal. Yang bisa kubilang: ini momentum yang didukung volume, bukan lonjakan sepi. Ini analisis data, bukan saran beli/jual ya."

*Reasoning demonstrated: market-relative comparison (token vs total market), volume confirmation, attention signal, explicit limit of what the data can claim.*

### Example B — market-wide move (nothing token-specific)

> **User:** BTC
>
> **Data fetched:** `quotes/latest` BTC → **+0.8% (24h), −0.3% (1h)**, volume **−6%**. `global-metrics` → total market **+0.9% (24h)**, BTC dominance flat.
>
> **Agent's answer (sketch):**
> "BTC $97,240, **+0.8% (24h)** — tapi ini bukan cerita tentang BTC. Total pasar naik +0.9% di periode yang sama dan volume BTC justru turun 6%, jadi BTC cuma **ikut arus pasar**, nggak ada sinyal khas BTC yang kelihatan dari data CMC saat ini. Pergerakan 1 jam terakhir malah −0.3%: datar. Kalau ada yang bilang 'BTC lagi ada apa-apa', data 24 jam terakhir belum mendukung klaim itu."

*Reasoning demonstrated: refusing to manufacture a story when the token simply tracks the market.*

### Example C — the honest "no clear cause" (the honesty path)

> **User:** why did KITE dump?
>
> **Data fetched:** `quotes/latest` KITE → **−31.8% (24h)**, volume **−45%**, market cap small (rank #612). `global-metrics` → market **+1.2%**. Not in trending. No other corroborating signal.
>
> **Agent's answer (sketch):**
> "Honest answer: **the data doesn't show a clear cause.** KITE is down −31.8% in 24h while the overall market is *up* +1.2%, so this is token-specific — but its 24h volume actually *fell* 45% during the drop. A fall on shrinking volume in a small-cap token (rank #612) usually means thin liquidity: relatively small sell orders can move the price a lot, and CMC price/volume data alone can't tell us who sold or why. Anyone claiming a definite reason from this data alone would be guessing. What I can say: it wasn't the market, and it wasn't a volume stampede."

*Reasoning demonstrated: negative inference done properly — ruling out causes the data contradicts, and declining to invent the rest.*

---

## 3. CMC API surface

Base: `https://pro-api.coinmarketcap.com`, key in the `X-CMC_PRO_API_KEY` header. Marks: **VERIFIED** = the endpoint/field/tier fact appears in CoinMarketCap's own published Academy/resource guides (coinmarketcap.com, read 2026-11-28); **ASSUMED** = plausible from the API's public shape but not confirmed in a CMC source we read. Plan figures are from CMC-published pricing summaries (Aug–Sep 2026): **Startup = 450,000 call credits/month, 600 req/min, 80+ endpoints** (Basic free tier = 15,000 credits/month). The hackathon grants Startup free for the hackathon's duration; the exact credit grant under the hackathon arrangement is **ASSUMED** to equal the standard Startup allowance.

| Endpoint | Used for | Mark | Tier note |
|---|---|---|---|
| `/v3/cryptocurrency/quotes/latest` | Core per-token data: price, % change 1h/24h/7d/30d, volume 24h, market cap, rank. Refreshes ~60s. | **VERIFIED** | Core endpoint, available from Basic up. |
| `/v1/cryptocurrency/map` | Symbol/name → CMC ID resolution; cached hard (see §4). | **VERIFIED** | Core endpoint. |
| `/v3/cryptocurrency/listings/latest` | `/movers`: top-100 universe, sorted/filtered locally by % change & volume. | **VERIFIED** | Core endpoint; also CMC's documented fallback when trending is plan-gated. |
| `/v1/global-metrics/quotes/latest` | Market context: total market cap + its change, BTC/ETH dominance. | **VERIFIED** | Core endpoint (cited in CMC's Nexo/Yahoo integration write-ups). |
| `/v1/cryptocurrency/trending/latest` | Attention signal: is this token trending right now? | **VERIFIED** (exists) | **Paid: requires Startup or higher** — 403 `Error 1006` on Basic. Our hackathon Startup grant should include it; design degrades gracefully if it 403s (see §7). |
| `/v1/cryptocurrency/trending/gainers-losers` | Cross-check for `/movers`; attention + momentum combined. | **VERIFIED** (exists) | Same paid gate as trending/latest (Startup+). Optional — `/movers` works from listings alone. |
| `/v3/fear-and-greed/latest` | Market mood garnish (one line max in answers). | **VERIFIED** | Cited in CMC guides as available on Basic. |
| `/v1/altcoin-season-index/latest` | Regime garnish: "money rotating to alts" support signal. | **VERIFIED** | Cited in CMC guides as available on Basic. |
| `/v2/cryptocurrency/info` | Token name/logo/description for answer headers. | **VERIFIED** | Core endpoint. Nice-to-have; v1 can skip it (name/symbol come from `map`). |
| `/v2/cryptocurrency/market-pairs/latest` | Exchange-level liquidity detail. | **VERIFIED** (exists) | Plan-gated (403 on Basic documented); Startup availability **ASSUMED**. **Not in v1** — listed only so nobody designs against it by accident. |
| CMC content/news endpoints (any) | Headline garnish for "why". | **ASSUMED / UNVERIFIED** | We did **not** verify a news endpoint's path or tier in a CMC source. The design therefore **never depends on news**: reasoning runs on market data alone; if a content endpoint turns out to be available on the key, it is garnish, not a load-bearing signal. |
| `/v1/community/trending/token`, `/v1/community/trending/topic` | Community attention. | **VERIFIED** (exist) | Require **Standard/Professional/Enterprise** per CMC guides — **above Startup**, so out of scope. |

**Credit economics (design assumptions, stated honestly):** CMC meters credits roughly by data points returned (≈1 credit per 100 data points, plus per extra currency conversion), and batching many assets into one call is cheap. One `/why` answer costs ≈ 1 quotes call (single asset, USD only) + amortised cached context calls ≈ **1–3 credits**. Even at the free Basic allowance (15,000/mo) the demo would survive; at Startup (450,000/mo) credits are ample — but we budget anyway (§4), because "we engineered around the credit model" is Product Excellence evidence, and because it protects the key if the bot gets shared around during judging.

---

## 4. Architecture

```
Telegram user
    │  (long polling — no public webhook/domain needed on this VM)
    ▼
┌───────────────────────────── bot.py (Python) ─────────────────────────────┐
│  handlers: free-form msg · /why · /movers · /start · /help                │
│  symbol resolver: text → CMC ID via cached map (fuzzy on name/symbol)     │
│  per-user cooldown (10 s) + daily credit budget guard                     │
└──────────────┬───────────────────────────────┬────────────────────────────┘
               ▼                               ▼
      ┌─────────────────┐             ┌──────────────────────┐
      │  CMC client      │             │  Reasoning layer      │
      │  cmc.py          │── signals ─▶│  reason.py            │
      │  cache + budget  │   (JSON)    │  Groq gpt-oss-120b    │
      │  fixture mode    │             │  house hard rules §5  │
      └────────┬─────────┘             └──────────────────────┘
               ▼
   pro-api.coinmarketcap.com  ── or ──  fixtures/*.json (pre-key dev)
```

**Components**

- **Bot layer** — Python + a mainstream Telegram library, **long polling** (the VM has no public inbound endpoint; polling removes the webhook/domain problem entirely). Messages parsed for: bare symbol, bare name, or a natural question (symbol extraction via the cached map; question words in ID/EN stripped). Replies in the user's detected language (ID/EN).
- **CMC client (`cmc.py`)** — the *only* module that talks to CMC. Responsibilities:
  - **Caching with TTLs matched to CMC's own refresh cadence** (cadences per CMC guides): quotes **60 s**, listings **5 min** (for `/movers`), global metrics **5 min**, trending **10 min**, fear & greed **15 min**, altcoin season **15 min**, `map` **24 h**. A cache hit costs zero credits — the single biggest budget lever, since market context is shared across all users and questions.
  - **Credit budget ledger**: a small local counter (SQLite or JSON) recording credits spent per day (read from each response's `status.credit_count` where present). Soft daily cap (default 5,000 credits/day during development & judging; configurable) — on cap, the bot answers from cache if possible and otherwise says plainly that today's data budget is used up. Never silently fails.
  - **429/backoff handling**: exponential backoff on HTTP 429; on 403 plan errors, mark that endpoint family unavailable for the session and degrade (e.g. no trending signal) instead of crashing.
  - **Fixture mode**: `CMC_MODE=fixture` env switch — the client returns recorded JSON responses from `fixtures/` (hand-built from the documented response shapes, clearly synthetic values) keyed by endpoint+params. The entire bot — parsing, reasoning, Telegram layer — is developed and demo-able against fixtures **before the API key exists**. `CMC_MODE=live` + `CMC_API_KEY` in env flips it to the real API with no code change. (Key lives in env/secure storage only — never in the repo, same discipline as our other connectors.)
- **Reasoning layer (`reason.py`)** — builds one compact signals JSON (token block, market block, attention block, each value labelled with its source endpoint and timestamp), sends it to Groq `openai/gpt-oss-120b` (temperature low, mirroring Report Polisher's 0.2) via our existing Groq connector pattern, under the §5 system prompt. Output is plain chat text (Telegram-friendly, light markdown only).
- **Signal computation before the LLM**: cheap deterministic pre-computation in Python — token-vs-market delta, volume-change direction, 1h-vs-24h alignment (continuation vs spike) — passed to the model as *labelled observations*, so the model's job is judgement and phrasing, not arithmetic. This is deliberate: LLMs are unreliable calculators; the design keeps arithmetic in code and reasoning in the model.

**Data flow for one `/why SOL`:** resolve symbol → fetch quotes (cache-aware) → fetch global metrics + trending (cache, shared) → compute deltas → signals JSON → Groq → answer with inline figures → log question + credits spent (no user content stored beyond counters).

---

## 5. Reasoning design — the system prompt's hard rules

This section is the heart of the Track 2 claim ("reasons, not repeats") and mirrors the Report Polisher's grounded-generation discipline (`~/workspace/apps/report-polisher/polish.py`: never invent facts, mark missing info, keep judgements honest), adapted from reports to market analysis:

1. **Only the provided numbers exist.** The model may use *only* figures present in the signals JSON. No remembered prices, no external events, no "reportedlys". If a figure isn't in the JSON, it doesn't exist for this answer.
2. **Cite figures inline.** Every substantive claim carries its number ("+18.2% in 24h", "volume +64%"). A claim without a number from the data is not allowed to ship.
3. **Observation vs inference, labelled.** Structure: what the data shows (observation) → what that pattern usually means (inference, hedged: "biasanya", "suggests") → what the data *cannot* tell us (limit). Never present inference as fact.
4. **Compare, don't just report.** A move is only "big" relative to something: the market's move in the same window, the token's own 7d context, its volume baseline. The token-vs-market delta is mandatory in every answer.
5. **The honesty clause.** If signals are thin, contradictory, or the move is small-cap noise, the answer must say the data doesn't show a clear cause — and explain *why* it can't (e.g. falling volume, tiny liquidity, market flat). A confident-sounding fabrication is the one unforgivable output.
6. **Missing data is marked, not filled.** If an endpoint was unavailable (plan gate, outage), the answer proceeds without it and, where it matters, notes the gap — the natural-language cousin of the Polisher's `[MISSING: ...]` rule.
7. **No financial advice. Ever.** No buy/sell/hold recommendations, no price predictions, no "will go up". Analysis of what already happened + what patterns it resembles, full stop. A short disclaimer line closes every substantive answer.
8. **Answer in the user's language** (Indonesian or English as asked), plain and compact — a Telegram message, not an essay. Target ≤ ~180 words.

**Classification vocabulary** (the model must pick from these, with evidence): *volume-backed / thin*; *token-specific / market-wide / mixed*; *continuation / spike / reversal-early*. Forced-choice labels make the reasoning auditable — a judge can check each label against the cited figures, which is exactly the "agent reasons" evidence.

---

## 6. Scope

**v1 (must ship):**
- Free-form + `/why` single-token analysis (the core loop above).
- `/movers` — top 5 gainers + top 5 losers (24h) from the top-100 by market cap, one-line reasoned read each (batched: one listings call + cached context; per-token quotes only if credits allow — otherwise the read uses listings fields, which carry the same % / volume fields).
- `/start` / `/help` with capability + not-advice framing.
- Fixture mode + live mode; cache + credit budget ledger; graceful degradation on plan-gated endpoints.
- Bilingual ID/EN answers.

**Deferred (explicitly out of v1):**
- Price alerts / watchlists / scheduled digests — real state + scheduling complexity; only if v1 ships early *and* stable (stretch, post-submission-1 polish if the timeline somehow gifts us days).
- Portfolio tracking, per-user saved tokens.
- Charts/images (CMC data rendered as images) — Telegram text is the demo surface; charts are a Track 3 instinct, not Track 2.
- Multi-token comparisons ("SOL vs AVAX") — natural v2; v1 answers one token per question.
- Any on-chain/DEX data — CMC Pro market data is the required primary layer; DEX endpoints add plan and complexity risk for zero judging points here.

---

## 7. Build plan — 28 Nov → 9 Dec 2026 (all WIB)

Deadline is **Thu 10 Dec 07:00 WIB**; the plan targets submission on **9 Dec**, keeping deadline morning as pure buffer. (This track runs in parallel with our Gnome Tavern build — milestones are sized part-time accordingly.)

| Date | Milestone |
|---|---|
| **Sat 28 Nov** | Design approved. **USER HAND-STEPS (critical path, day 1):** ① CMC key signup (Company Name "DoraHacks"); ② BotFather `/newbot` token. Meanwhile: repo scaffold, fixture JSON set built from documented response shapes, README skeleton. |
| Sun 29 Nov | `cmc.py` (cache, budget ledger, backoff, fixture mode) complete against fixtures; unit checks on recorded responses. |
| Mon 30 Nov | Reasoning layer: signal computation + §5 system prompt; offline end-to-end runs in fixture mode against the three §2 scenarios + adversarial cases (flat market, missing trending, unknown symbol). |
| Tue 1 Dec | Telegram layer wired (long polling, handlers, cooldown, language detection); full bot demo-able in fixture mode. |
| Wed 2 Dec | **Live integration** (assuming key landed): flip to live mode, verify each endpoint against the real key, record which optional endpoints the Startup grant actually authorises (403s logged, degradation confirmed). If the key hasn't landed, this day is fixture-mode polish instead — the plan does not stall. |
| Thu 3 Dec | Hardening: error paths (unknown symbol, delisted token, CMC outage, Groq timeout), credit-cap behaviour, answer-length discipline. |
| Fri 4 Dec | Catch-up buffer + live-fire testing with real market questions across a full day of market conditions. |
| Sat 5 Dec | README final (setup instructions, architecture, credit-budget design, honesty rules); repo public & clean (no keys, fixtures labelled synthetic). |
| Sun 6 Dec | Demo video shoot (shot list below); DoraHacks project page drafted (fields below). |
| Mon 7 Dec | Polish pass: answer quality review on 10 real questions, wording, disclaimer consistency. Final live test pass. |
| Tue 8 Dec | Submission package dry-run: every DoraHacks field filled, links checked from a logged-out view. Submit today if everything is green. |
| **Wed 9 Dec** | **SUBMIT** (if not already). Rest of day = buffer. |
| Thu 10 Dec 07:00 | Hard deadline — nothing scheduled here on purpose. |

**Demo video shot list** (video is REQUIRED by the hackathon; the deep dive found **no official length cap** — our house rule: keep it short, target ≤ ~2–3 min):
1. (0:00) Title + one-liner: "WhyMove — ask why a token moved."
2. Live Telegram: `kenapa SOL naik?` → the reasoned answer, figures visible.
3. Live Telegram: a market-wide case (BTC on a flat day) → the "it's just the market" answer.
4. Live Telegram: an obscure dump → the honest "data doesn't show a clear cause" answer. *(This shot is the differentiator — most demos only show the bot being right; ours shows it being honest.)*
5. Quick architecture card: CMC API (primary layer) → signal computation → Groq reasoning; cache/credit-budget note.
6. Close: repo + live bot handle.

**DoraHacks project page fields to prepare:** project name + tagline; problem / solution / how-it-works (reasoning pipeline); track = AI Agents & Automation; GitHub repo link; live demo = the Telegram bot link (`t.me/<bot>`); demo video link; tech stack (Python, CMC Pro API, Groq gpt-oss-120b, Telegram); "what's novel" paragraph (forced-choice classification + honesty clause + credit engineering).

---

## 8. Risks & open questions

| # | Risk / question | Handling |
|---|---|---|
| R1 | **CMC key signup is the user's hand-step and gates live mode.** No key = disqualification, full stop. | Day-1 critical path (28 Nov). Build proceeds in fixture mode so a late key costs polish time, not the project. If signup hits a wall (verification email, plan selection confusion), escalate immediately — do not let it drift. |
| R2 | **BotFather token is a second user hand-step** (create bot, copy token). | Also 28 Nov, ±2 minutes, paired with R1 in one sitting. Token goes to secure storage/env only, never the repo or chat logs beyond the setup moment. |
| R3 | **Endpoint availability on the hackathon Startup grant is not fully knowable in advance.** Trending is documented as Startup+, but the hackathon grant's exact shape is ASSUMED = standard Startup. | Design degrades gracefully per endpoint family (403 → signal marked unavailable → reasoning proceeds; §5 rule 6). Live-verification day (2 Dec) records ground truth. |
| R4 | **Credit exhaustion** if the bot is shared widely during judging or a handler loops. | Cache TTLs + per-user cooldown + daily soft cap + batched calls (§4). The budget ledger makes spend auditable. Startup's 450k/mo makes this a managed risk, not a likely one. |
| R5 | **LLM invents a cause** (the classic failure of "why did it move" bots). | §5 hard rules + deterministic pre-computation + forced-choice labels; adversarial fixture tests (Ex. C pattern) in the 30 Nov milestone specifically hunt for fabrication. |
| R6 | **Groq free-tier rate limits** under demo load. | Low temperature, short outputs; cache identical questions briefly at the bot layer (same symbol within 60 s → same underlying data anyway). Fallback: queue-and-retry once, then an honest "busy, try again" message. |
| R7 | **Video length / format specifics** for this hackathon. | Deep dive recorded a required video but **no official cap**; we keep it short (≤ ~2–3 min) and hosted at a stable link. Re-check the DoraHacks page once before submission day in case requirements were updated. |
| R8 | **"Newly built for this hackathon"** — our Groq connector pattern and Polisher prompt discipline predate it. | The *project* (bot, CMC client, reasoning design for market data) is new; reusing our own infrastructure patterns is normal engineering. README states plainly what was built for this hackathon. No third-party code copied. |
| R9 | Open question: does the judging panel interact with the live bot, or judge from video/repo? | Assume both: bot must be up and responsive through the judging window (10–16 Dec), and the video must stand alone without the bot. Keep the VM service running; note the bot's uptime as a post-submission checklist item. |
| R10 | Open question: exact credit grant & endpoint list under the "DoraHacks" Startup arrangement. | Unknowable until the key exists; resolved empirically on 2 Dec and documented in the README's setup section. |

---

*Design prepared 2026-11-28. Sources for §3: CoinMarketCap Academy & API resource guides (coinmarketcap.com), read 2026-11-28 — endpoint paths, refresh cadences, plan-gate behaviour (HTTP 403 / error 1006 on Basic for trending & market-pairs), and plan credit figures (Startup 450,000 credits/mo, 600 req/min) as published Aug–Sep 2026. Anything not traceable to those sources is marked ASSUMED in place.*
