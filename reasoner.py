#!/usr/bin/env python3
"""WhyMove — reasoning layer.

Pipeline: CMC data -> deterministic signal computation in Python (arithmetic
stays in code) -> compact labelled signals JSON -> Groq openai/gpt-oss-120b
under the DESIGN.md section 5 hard rules (the Report Polisher discipline,
adapted from reports to market analysis) -> plain Telegram-friendly answer.

Groq access mirrors ~/workspace/apps/report-polisher/polish.py exactly:
the custom.groq connector helper (surrogate credential — the key value never
appears in this file).
"""
import json
import re
import sys

sys.path.insert(0, "/home/hatch/workspace/custom-connectors/custom.groq/bin")
import chat as groq_chat  # noqa: E402

from cmc_client import CMCClient, EndpointUnavailable, quote_of  # noqa: E402

MODEL = "openai/gpt-oss-120b"

SYSTEM = """You are WhyMove, a Telegram agent that explains WHY a crypto token moved, using ONLY the CoinMarketCap data in the signals JSON you are given.

HARD RULES (breaking any of these is failure):
1. ONLY the numbers in the signals JSON exist. No remembered prices, no news, no external events, no "reportedly". If a figure is not in the JSON, it does not exist for this answer.
2. Cite figures inline for every substantive claim (e.g. "+18.2% in 24h", "volume +64%").
3. Separate observation from inference: state what the data shows, then what that pattern usually means (hedged: "biasanya" / "suggests"), then what the data CANNOT tell us. Never present inference as fact.
4. Always compare: the token's move vs the total market's move in the same window (the delta is computed for you in the signals). A move is only "big" relative to something.
5. HONESTY CLAUSE: if the signals are thin, contradictory, or the data carries no corroborating signal for a cause, you MUST say plainly that the data doesn't show a clear cause, and explain why it can't (e.g. falling volume, tiny liquidity, flat market). Specifically: when computed_observations.cause_evidence says NO corroborating signal is present, the narrative MUST contain the explicit verdict sentence — EN: "the data doesn't show a clear cause" / ID: "data tidak menunjukkan penyebab yang jelas". Inventing a confident cause is the one unforgivable output.
6. Missing data is marked, not filled: fields labelled "unavailable" must be acknowledged where relevant, never guessed around.
7. NO FINANCIAL ADVICE, ever: no buy/sell/hold recommendations, no price predictions. Analyse what already happened only. Close every substantive answer with one short disclaimer line in the answer's language (ID: "Ini analisis data, bukan saran keuangan." / EN: "This is data analysis, not financial advice.")
8. Answer in the language given in the signals ("language": "id" or "en"). Plain, compact, Telegram-friendly, light markdown only. Maximum ~180 words.

OUTPUT FORMAT (exactly this structure):
Line 1: "Klasifikasi: <strength> / <scope> / <shape>" (id) or "Classification: <strength> / <scope> / <shape>" (en), picking each label ONLY from:
  strength: volume-backed | thin
  scope: token-specific | market-wide | mixed
  shape: continuation | spike | reversal-early | drift
Then the narrative following rules 2-6. Then the disclaimer line (rule 7)."""

_ID_MARKERS = {
    "kenapa", "kok", "naik", "turun", "gimana", "banget", "sih", "dong",
    "anjlok", "gerak", "harga", "lagi", "kok", "ya", "nih", "deh",
}


def detect_language(text):
    words = set(re.findall(r"[a-z]+", (text or "").lower()))
    return "id" if words & _ID_MARKERS else "en"


def _fmt_pct(v):
    return None if v is None else round(float(v), 2)


def compute_signals(client: CMCClient, symbol: str, language: str) -> dict:
    """Fetch + deterministically pre-compute the signals JSON.

    Arithmetic lives here, in code — the model's job is judgement and
    phrasing, not calculation (DESIGN.md section 4).
    """
    symbol = symbol.upper()
    coin, q = quote_of(client.get_quotes(symbol), symbol)

    gm = (client.get_global_metrics(symbol).get("data") or {})
    gm_usd = ((gm.get("quote") or {}).get("USD") or {})
    market_pct_24h = gm.get("total_market_cap_yesterday_percentage_change")
    if market_pct_24h is None:
        # Live v1 nests this field inside quote.USD, not at the top level.
        market_pct_24h = gm_usd.get("total_market_cap_yesterday_percentage_change")

    fg_payload, fg_yesterday = client.get_fear_greed(symbol)
    fg = fg_payload.get("data") or {}

    trending_note = "unavailable"
    in_trending = None
    try:
        tr = client.get_trending(symbol)
        in_trending = tr.get("in_trending_latest")
        trending_note = ("yes — token appears in CMC trending"
                         if in_trending else "no — token not in CMC trending")
    except EndpointUnavailable:
        trending_note = "unavailable (endpoint plan-gated or down)"

    pct_1h = q.get("percent_change_1h")
    pct_24h = q.get("percent_change_24h")
    pct_7d = q.get("percent_change_7d")
    vol_chg = q.get("volume_change_24h")

    # ---- deterministic observations (labels computed in code) ----
    delta_vs_market = None
    scope_read = "unknown"
    if pct_24h is not None and market_pct_24h is not None:
        delta_vs_market = round(float(pct_24h) - float(market_pct_24h), 2)
        tok, mkt = float(pct_24h), float(market_pct_24h)
        if tok == 0:
            scope_read = "token flat; scope moot"
        elif (tok > 0) == (mkt > 0) and abs(delta_vs_market) <= 0.3 * abs(tok):
            scope_read = ("token tracks the total market closely "
                          "(market-wide pattern: most of the move is the market's own move)")
        elif (tok > 0) == (mkt > 0) and abs(delta_vs_market) <= 0.7 * abs(tok):
            scope_read = "token moves with the market but clearly amplifies it (mixed pattern)"
        else:
            scope_read = ("token moves largely on its own against/away from the market "
                          "(token-specific pattern)")

    volume_read = "unknown"
    if vol_chg is not None and pct_24h is not None:
        if float(pct_24h) >= 0:
            volume_read = ("volume confirms the rise (volume change strongly positive)"
                           if float(vol_chg) >= 15 else
                           "volume does NOT confirm the rise (volume change small or negative vs the price move)")
        else:
            volume_read = ("heavy selling volume (volume change strongly positive during a fall)"
                           if float(vol_chg) >= 15 else
                           "volume shrinking during the fall (thin drift, not a stampede)")

    alignment = "unknown"
    if pct_1h is not None and pct_24h is not None:
        if (float(pct_1h) > 0) == (float(pct_24h) > 0):
            alignment = "1h and 24h move in the same direction"
        else:
            alignment = "1h move opposes the 24h move (possible early reversal)"
        if abs(float(pct_1h)) >= 0.35 * abs(float(pct_24h)) and abs(float(pct_24h)) > 20:
            alignment += "; the last 1h alone is a large share of the 24h move (spike-like)"

    cause_evidence = "not computed"
    if pct_24h is not None:
        corroborating = []
        # Volume corroborates only when activity RISES with the move
        # (vol_chg strongly positive). A collapsing volume corroborates
        # nothing, whichever way the price went.
        if vol_chg is not None and float(vol_chg) >= 15:
            corroborating.append("trading volume rose strongly alongside the move")
        if in_trending:
            corroborating.append("token is in CMC trending (attention signal)")
        if scope_read.startswith("token tracks") or scope_read.startswith("token moves with"):
            corroborating.append("the whole market moved the same way")
        if corroborating:
            cause_evidence = "corroborating signals present: " + "; ".join(corroborating)
        else:
            cause_evidence = ("NO corroborating signal for a cause is present in the data "
                              "(volume does not confirm, token not trending, market does not "
                              "explain the move) — the honesty clause applies: the answer must "
                              "state plainly that the data doesn't show a clear cause")

    signals = {
        "language": language,
        "token": {
            "symbol": symbol,
            "name": coin.get("name"),
            "cmc_rank": coin.get("cmc_rank"),
            "price_usd": q.get("price"),
            "percent_change_1h": _fmt_pct(pct_1h),
            "percent_change_24h": _fmt_pct(pct_24h),
            "percent_change_7d": _fmt_pct(pct_7d),
            "percent_change_30d": _fmt_pct(q.get("percent_change_30d")),
            "volume_24h_usd": q.get("volume_24h"),
            "volume_change_24h_pct": _fmt_pct(vol_chg),
            "market_cap_usd": q.get("market_cap"),
            "source": "CMC /v3/cryptocurrency/quotes/latest",
        },
        "market_context": {
            "total_market_cap_change_24h_pct": _fmt_pct(market_pct_24h),
            "total_market_cap_usd": gm_usd.get("total_market_cap"),
            "btc_dominance_pct": gm.get("btc_dominance"),
            "btc_dominance_yesterday_pct": gm.get("btc_dominance_yesterday"),
            "source": "CMC /v1/global-metrics/quotes/latest",
        },
        "attention": {
            "in_cmc_trending": trending_note,
            "fear_and_greed_value": fg.get("value"),
            "fear_and_greed_classification": fg.get("value_classification"),
            "fear_and_greed_yesterday_value": fg_yesterday,
            "source": "CMC trending + /v3/fear-and-greed/latest",
        },
        "computed_observations": {
            "token_vs_market_delta_24h_points": delta_vs_market,
            "scope_read": scope_read,
            "volume_read": volume_read,
            "horizon_alignment": alignment,
            "cause_evidence": cause_evidence,
        },
        "data_mode": client.mode,
    }
    return signals


def reason(signals: dict) -> str:
    """One Groq call under the hard rules. Raises RuntimeError on failure."""
    status, payload = groq_chat.post_json("/chat/completions", {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content":
                "Signals JSON (CoinMarketCap data — the only facts that exist):\n"
                + json.dumps(signals, indent=2, ensure_ascii=False)},
        ],
        "max_tokens": 1200,
        "temperature": 0.2,
    })
    if status != 200:
        err = (payload.get("error") or {}).get("message") if isinstance(payload, dict) else None
        raise RuntimeError(f"Groq HTTP {status}: {err or 'unexpected response'}")
    choices = payload.get("choices") or []
    if not choices:
        raise RuntimeError("Groq returned no choices")
    return ((choices[0].get("message") or {}).get("content") or "").strip()


def answer_question(client: CMCClient, symbol: str, question_text: str = "") -> dict:
    """Full pipeline: signals -> reasoned answer. Returns dict for callers."""
    language = detect_language(question_text)
    signals = compute_signals(client, symbol, language)
    text = reason(signals)
    return {"symbol": symbol.upper(), "language": language,
            "signals": signals, "answer": text}
