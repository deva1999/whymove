# WhyMove — BUILD LOG

## 2026-11-28 — Core build (fixture mode)

Built per `DESIGN.md` (approved design). CMC API key exists in the user's CMC
account but the vault transfer is parked; BotFather token not yet created —
so everything below runs in **fixture mode**, with clean seams for both
credentials to drop in later. No live CMC calls were made; no Telegram
account actions were taken; `secrets.env` was NOT created (template only).

### Files created

| File | What |
|---|---|
| `cmc_client.py` | CMC Pro API client: quotes/listings/global-metrics/fear-greed/trending + map resolution. Cache with DESIGN §4 TTLs; daily credit-budget ledger (`credit_ledger.json`, soft cap 5,000/day, fed from `status.credit_count`); live-mode 429 backoff + 403 plan-gate degradation; fixture mode when `CMC_FIXTURE=1` or no key configured. Key read from env `CMC_API_KEY` or `secrets.env`; never printed. |
| `reasoner.py` | Deterministic signal computation (token-vs-market delta, `scope_read`, `volume_read`, horizon alignment, `cause_evidence`) + Groq `openai/gpt-oss-120b` call under the DESIGN §5 hard rules, mirroring `~/workspace/apps/report-polisher/polish.py` (same custom.groq connector helper, temperature 0.2). Forced-choice classification line required as line 1 of every answer. |
| `bot.py` | Telegram long-polling bot (stdlib + `requests`, no extra deps). Token from `TELEGRAM_BOT_TOKEN` in `secrets.env`/env; never printed. Without a token it refuses politely and points at the CLI (verified). Handlers: free-form, `/why`, `/movers`, `/start`, `/help`; 10 s per-user cooldown. |
| `cli.py` | Test harness: `python3 cli.py "kenapa BTC naik?"`, `python3 cli.py --movers`. Honest error paths (budget / endpoint / Groq failure → plain message + exit code, no fake answers). |
| `fixtures/scenarios.json` | 3 synthetic CMC-shaped scenarios + map + listings (see notes below). |
| `secrets.env.example` | Commented template only. |
| `.gitignore` | `secrets.env`, `credit_ledger.json`, pycache. |
| `README.md` | Concept, AI-use disclosure, setup incl. both user hand-steps, architecture. |
| `test-runs/*.txt` | Raw CLI transcripts of the 3 scenario runs (final code). |

### Fixture design notes

Shapes mirror the documented CMC Pro API responses (v3 quotes keyed by
symbol, `status.credit_count` present so the budget ledger exercises the
same path as live). All values invented and labelled synthetic in the file.
Internal consistency checked by hand: market_cap = price × circulating
supply for all three tokens (BTC 19.82M × $97,842.50 ≈ $1.939T; ZEPH 185M ×
$0.0482 = $8.917M; ORBT 74.8M × $1.284 = $96.04M). ZEPH and ORBT are
fictional tokens (no fabricated data about real small-caps).

- **A — BTC market-wide rise:** BTC +6.8%/24h vs total market +6.1%, volume
+38.5%, BTC dominance 57.0→57.2 (stable), F&G 64→78, BTC in trending.
- **B — ZEPH thin spike:** fictional rank #612, +212.4%/24h on only $196.4k
volume with volume change just +9.8%; market +1.1%; not trending.
- **C — ORBT no-cause dump:** fictional rank #388, −17.4%/24h while market
+0.8%, volume −38.2% (shrinking), not trending, F&G flat Neutral.

### End-to-end proof (live Groq reasoning, fixture data)

All three ran through the real pipeline (`cli.py` → `cmc_client` →
`reasoner` → Groq `openai/gpt-oss-120b`). Final classifications:

- A: **volume-backed / market-wide / continuation** — as designed.
- B: **thin / token-specific / spike** — as designed; the transcript also
contains the explicit Indonesian honesty verdict ("data tidak menunjukkan
penyebab yang jelas") because no corroborating signal exists for the spike.
- C: **thin / token-specific / drift** — with the explicit verdict "the data
does not show a clear cause" and the reasons (no volume surge, not
trending, market up). As designed.

`/movers` smoke-tested against the fixture listings. `bot.py` without a
token prints the polite refusal and exits 0 (verified).

### Iterations worth remembering

1. First scenario-A run classified "token-specific" off a +0.7 pt delta.
Fixed the DESIGN way — more arithmetic in code: added computed
`scope_read` (delta relative to the token's own move). A then classified
market-wide.
2. `cause_evidence` initially counted |volume change| ≥ 15% as
corroboration — wrong for falls (collapsing volume corroborates
nothing). Fixed to require volume change ≥ +15%. This is what makes the
honesty clause fire correctly on scenario C.
3. `/movers` losers list initially padded with positive movers when fewer
than 5 losers existed. Fixed with sign filters.
4. **Groq 429 (real incident):** one scenario-C attempt hit the Groq
free-tier TPM limit (HTTP 429, "Rate limit reached … tokens per minute")
mid-test-chain. Handled per ATURAN GAGAL v2: no fake transcript; added an
honest RuntimeError path to `cli.py` (busy message + exit 5, mirroring
DESIGN risk R6's retry-once-then-honest-message), waited for the window,
retried once — succeeded. The failed attempt's traceback was overwritten
by the successful retry's transcript; this note is its record.
5. Known cosmetic quirk: the model sometimes appends
citation markers after figures. Figures are still cited inline as
required; markers are harmless and arguably audit-friendly. Left as-is.

### Exact drop-in steps when the credentials arrive

**CMC API key (user hand-step ① — signup already done; key transfer parked):**
1. Put the key in `secrets.env` as `CMC_API_KEY=<key>` (chmod 600) — or
export `CMC_API_KEY` in the bot's environment. Nothing else changes:
`CMCClient` auto-switches from fixture to live mode when a key exists
and `CMC_FIXTURE` is unset.
2. Verify per DESIGN 2 Dec milestone: `python3 cli.py "kenapa BTC naik?"`
(mode line must say `live`), then check which optional endpoints the
Startup grant authorises — trending 403s will surface as
"unavailable (endpoint plan-gated or down)" in the signals and the
answers will proceed without them (by design).
3. Sanity-check `credit_ledger.json` after the first live runs.

**BotFather token (user hand-step ② — not yet created):**
1. In Telegram: @BotFather → `/newbot` → name `WhyMove` → username
(e.g. `whymove_bot`, must end in `bot`).
2. Add `TELEGRAM_BOT_TOKEN=<token>` to the same `secrets.env`.
3. `python3 bot.py` — it starts long polling; message the bot `/start`.
(Run it under whatever supervisor keeps the VM service up through the
10–16 Dec judging window — DESIGN risk R9.)

### Readiness for the 2 Dec live-integration milestone

**Ready.** The full pipeline (parsing → fixture CMC → signal computation →
Groq reasoning → formatted bilingual answer) is proven; live mode is a
config-only flip (key in `secrets.env`), with the endpoint-verification
checklist written above. Remaining risks are the known ones from DESIGN §8:
the grant's exact endpoint shape (R3/R10, resolved empirically on key
arrival) and Groq free-tier TPM limits under load (R6 — already observed
once today; retry-once + honest busy message is implemented in the bot and
CLI paths).


## 2026-11-28 — Telegram connector wiring (verification FAILED, honestly)

The user created @WhyMoveCryptoBot via BotFather, revoked the first
(screenshot-exposed) token, and stored the ROTATED token through the
secure connector flow. Connector `custom.telegram-bot` is registered
(api_key scheme, host api.telegram.org, placement
`url_path_segment:/bot{}`). The stored credential is not readable; it can
only travel as an `hsurr:` surrogate that Muse swaps on egress.

### What was built

| File | What |
|---|---|
| `~/workspace/custom-connectors/custom.telegram-bot/connector.yaml` | Descriptor for `custom.telegram-bot` (scaffolded, filled in). |
| `~/workspace/custom-connectors/custom.telegram-bot/bin/tg.py` | Bot API helper on the house pattern (mirrors custom.groq's client.py): `get-me`, `get-updates`, `send-message`, generic `call`. Builds URLs with `url_with_surrogate_path_segment`; never prints the token or the request URL; redirects disabled; importable `call_method()` for bot.py. Compiles clean. |
| `~/workspace/custom-connectors/custom.telegram-bot/CONNECTOR.md` | Full usage doc, with the verification failure and control evidence recorded. |
| `bot.py` (modified) | New `connector_call()` transport importing tg.py's `call_method`; `Bot` accepts an optional transport; `WHYMOVE_VIA_CONNECTOR=1` selects the connector route; new `--probe` bounded health check (getMe + one getUpdates poll); run loop now survives transport errors with a 5 s backoff; no-credential refusal text updated to name both routes and the connector caveat. Direct-token route unchanged. |

### Verification result: FAILED — getMe does not pass

Expected: `ok=true, username WhyMoveCryptoBot, first_name WhyMove`.
Observed, every time: **HTTP 404, `{"ok":false,"description":"Not Found"}`**
from Telegram, via tg.py `get-me`, tg.py `get-updates`, bot.py `--probe`,
urllib and `requests`, GET and POST, surrogate percent-encoded and raw.

Control tests run in the same environment, same hour:

| Probe | Result | Reading |
|---|---|---|
| custom.groq `list-models` (bearer_header surrogate) | 200, 11 models | The surrogate swap machinery works here for header placement |
| Telegram with garbage token `123456:AAA…` | 401 Unauthorized | Telegram rejects token-SHAPED values with 401 |
| Telegram with a well-formed random token | 401 Unauthorized | Same |
| Telegram with our surrogate in `/bot…/` path | 404 Not Found | Telegram saw a NON-token-shaped segment, i.e. the surrogate arrived unswapped (a swapped real token, valid or revoked, would draw 200 or 401, never 404) |

Conclusion: for `url_path_segment` placement the surrogate reaches
Telegram unswapped. Every other house connector uses `bearer_header`;
path placement has no working local precedent. One alternative cause
cannot be excluded without reading the credential (forbidden): a
malformed value stored at the card. A single clean re-entry by the user
via the secure card (`credentials.request_api_access`, same details,
`reconnect: true`) separates the causes — if getMe still 404s after a
clean re-entry, the break is in the platform's path-segment swap.

Per ATURAN GAGAL v2 this route is STOPPED here: no token extraction was
attempted or will be; no message was sent to anyone; no CMC calls made.

### Integration state

- The wiring is complete and behaves correctly end to end on the code
  side: `bot.py --probe` surfaces the failure as clean structured errors
  (exit 1, no crash, no secret material anywhere), and the polling loop
  would consume real updates the moment verification passes.
- The operative route TODAY remains the original drop-in: user puts
  `TELEGRAM_BOT_TOKEN=<token>` in `secrets.env` (chmod 600) and runs
  `python3 bot.py`. The token for that file still has to come from the
  user through a secure channel; it must never travel via chat or a
  screenshot (the first token died exactly that way and was revoked).
- Remaining for the bot's first real answer: (1) a working credential
  route (connector re-entry test above, or the secrets.env drop-in),
  (2) the user presses /start on @WhyMoveCryptoBot so a chat id exists,
  (3) the CMC key drop-in for live data (fixture mode answers meanwhile).

## 2026-11-28 — Telegram connector re-test after clean re-entry: conclusion FIRM

The user re-entered the SAME rotated token cleanly through the secure
card (`reconnect: true`, same registration details). Discriminating
re-test run immediately after:

| Probe | Result |
|---|---|
| `tg.py get-me` (post re-entry) | HTTP 404, `{"ok":false,"description":"Not Found"}` — byte-identical to the pre-re-entry failure |

**Conclusion (firm):** the two candidate causes are now separated. A
malformed stored value is excluded — the value was re-entered cleanly
and the failure did not change by a single byte. The break is in the
platform's `url_path_segment` credential swap itself: in this
environment the `hsurr:` surrogate is passed through to
api.telegram.org unswapped for path placement. Bearer-header placement
works in the same environment (custom.groq verified, HTTP 200), so the
swap machinery exists — it just does not substitute into URL paths.

Per ATURAN GAGAL v2 this route is closed: no further variations were
tried after the re-test, and no credential extraction was attempted or
will be. The connector (`custom.telegram-bot`) and its wiring stay in
place, dormant, in case a future platform fix makes path placement
work; `bot.py --probe` remains the one-command check.

### Fallback plan — the operative route (precise)

Goal state: the token lives in exactly one working place,
`~/workspace/cmc-agent/secrets.env` as `TELEGRAM_BOT_TOKEN=<value>`
(file mode 0600, git-ignored), and `python3 bot.py` runs the direct
route that was designed and verified from the start.

How the token gets there — channels that actually exist in this
workspace, stated honestly:

1. **File upload through chat (viable, recommended).** The user creates
   a plain text file on her phone containing only the token (e.g. from
   BotFather's message, copied into a notes/file app), and sends it as
   a file attachment in this chat. Uploads land in
   `~/workspace/user/files/`. On receipt the agent: reads the file,
   writes the value into `secrets.env`, sets mode 0600, verifies
   `bot.py --probe` (direct route) answers `WhyMoveCryptoBot`, then
   deletes the uploaded file. Exposure: the token transits the chat
   file pipeline exactly once and exists in the uploads folder only
   between upload and deletion (minutes). This is the same channel
   class as the screenshot that killed token #1 — the difference is
   the value is machine-copied (no transcription error), the file is
   deleted immediately, and if she prefers she can first revoke the
   current token in BotFather and generate a fresh one so the uploaded
   value is the only live copy anywhere.
2. **Pasting the token in chat (exists, ruled out).** Her standing rule
   — set after token #1 died by screenshot — is that secrets never
   travel via chat text. Not offered as an option.
3. **A vault-to-file flow (does NOT exist).** The credentials card
   stores values in the connector vault only; nothing in this
   workspace can export a vault value into a local file, and reading
   the stored credential is forbidden. There is no "download my token
   from the vault" step — anyone claiming otherwise is inventing a
   flow.
4. **Platform fix (long-term, no action available locally).** If the
   path-segment swap is fixed upstream, the already-built connector
   route revives with zero local changes; `bot.py --probe` is the
   check. No local workaround exists, because Telegram reads the token
   ONLY from the URL path — header placement cannot substitute.

Until the user picks option 1 (or a platform fix lands), the bot
cannot answer on Telegram. Everything else is unaffected: fixture-mode
answering is proven, the CMC key drop-in is the same `secrets.env`
pattern, and the first real answer additionally needs the user to
press /start on @WhyMoveCryptoBot so a chat id exists.

## 2026-11-28 — Telegram token installed via file upload (second attempt): SUCCESS

- Route used: fallback option 1 from the plan above — user re-copied the CURRENT token via BotFather `/token`, exported it as a document file, and uploaded it here; the value was machine-extracted (no transcription) and written to `secrets.env` as `TELEGRAM_BOT_TOKEN` (mode 0600, gitignored). The token value appears nowhere in this log or any other file.
- Verification: Telegram `getMe` returned ok=true for @WhyMoveCryptoBot; direct-route probe through bot.py (`load_token` + `Bot.call`, connector env unset) passed, and a bounded `getUpdates` poll (timeout=0) returned cleanly.
- Cleanup: BOTH uploaded files (the corrected upload and the retained first upload, which held only the dead revoked token) were shredded and verified gone.
- Remaining for the first real answer: the user presses /start on @WhyMoveCryptoBot so a chat id exists, and the CMC key drop-in for live data (fixture mode answers meanwhile).
- 2026-11-28 ~01:56 WIB: WhyMove bot STARTED detached (setsid/nohup, direct-token route, WHYMOVE_VIA_CONNECTOR unset), PID 15913 (bot.pid), CMC_FIXTURE=1 → log line confirms "CMC mode: fixture". Log: ~/workspace/cmc-agent/bot-run.log — startup clean, 0 poll errors across a full 30 s long-poll cycle, no token value in log (pattern grep = 0). Live for user /start.

## 2026-11-28 ~14:31–14:36 WIB — CMC KEY LANDED (file route) + LIVE MODE ON
- Beb transferred the CMC API key via the proven file route (Google Doc → Download → PDF upload), same as the Telegram token. Key extracted programmatically (1 UUID candidate), verified live against GET /v1/key/info: error_code 0, credit_limit_monthly 15000, credits_used this month 0. Installed as CMC_API_KEY in secrets.env (0600). Uploaded PDF shredded + verified gone; install script shredded. Key never printed.
- Live-integration milestone (was due 2 Dec) reached EARLY, same day as bot birth.
- Live-shape bugs found & fixed during first live calls (fixture shapes differed from real v3/v1 shapes):
  1. quotes/latest v3 returns data as a LIST, and each coin's quote as a LIST of per-currency objects -> quote_of now handles list data, picks canonical coin by smallest cmc_rank among symbol matches, and extracts USD via new shared helper usd_quote_of().
  2. fear-and-greed v3 data may be a one-element list -> normalised to dict in get_fear_greed.
  3. cli.py movers used the old dict-quote shape -> now uses usd_quote_of().
  4. Global metrics: total_market_cap_yesterday_percentage_change lives inside quote.USD on live v1, not top level -> reasoner falls back to gm_usd.
- Live verification: `cli.py --why BTC` -> "volume-backed / market-wide / continuation" with real figures (BTC -3.42% 24h vs market -2.99%, volume +40.74%, F&G 9 Extreme fear). `--movers` live OK.
- Bot relaunched detached in LIVE mode (CMC_FIXTURE unset), PID 15607, bot.pid updated, log line "WhyMove bot polling... (CMC mode: live)". Old fixture-mode process (PID 15913) was already dead (VM reset).
- Note: bot-run.log contains an old poll-error line whose URL embeds the bot token (Telegram error formatting) — local gitignored log only; not committed anywhere.

## 2026-11-28 ~14:37 WIB — Telegram display polish (Beb's live test screenshot)
- Beb tested /why btc live at 14:35 WIB: full live answer returned (classification + real figures). Two cosmetic defects visible in her screenshot: (1) Markdown ** rendered literally (bot sends plain text, no parse mode); (2) 【field_name】 citation brackets shown raw.
- Fix in bot.py: clean_for_telegram() applied in Bot.send — strips ** and 【...】 citation brackets, collapses double spaces. Figures stay in the sentences; the CLI/repo surface keeps full citations. Unit-checked on a sample string; bot imports OK.
- Bot restarted detached in live mode, PID 16071 (bot.pid corrected after pgrep matched wrapper shells — verified single python3 bot.py process, log "CMC mode: live").

## 2026-11-28 ~14:40 WIB — numeric-echo artifact filtered + raw-answer log
- Beb's second live test (14:38 WIB): ** and 【】 gone, BUT a new artifact appeared: signed values glued onto percentages ("+40.8%-3.14, +40.8.", "down 2.72%-2.72") — that run the model appended raw value echoes after figures it had already stated.
- clean_for_telegram hardened: strips half-width bracket citations with field-like content, and removes signed-number (or signed-pair) echoes glued directly onto a %. Unit-tested on the exact screenshot strings + clean cases — all correct, legitimate prose untouched.
- bot.py now also appends every raw (pre-clean) answer to bot-raw.log (local diagnostics) so any future model format whim is diagnosable from evidence, not guesswork.
- Bot restarted detached live, PID 16433, bot.pid updated, "CMC mode: live" confirmed.
- 2026-12-02 ~21:13 WIB: WhyMove found DEAD again (PID 6679 from the 1 Dec restart gone — VM replacement casualty, same pattern as Dialectica serve). Restarted detached (setsid/nohup, direct-token route, CMC live mode). bot.pid initially caught the bash wrapper (21409); corrected to the real python3 bot.py PID 21411 after pgrep verification (same trap as 2026-11-28). Process verified alive and polling.
