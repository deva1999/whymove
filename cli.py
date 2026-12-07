#!/usr/bin/env python3
"""WhyMove — CLI test harness.

  python3 cli.py "kenapa BTC naik?"
  python3 cli.py BTC
  python3 cli.py --movers

Runs the full pipeline (CMC client -> signal computation -> Groq reasoning)
and prints the reasoned answer. In fixture mode (default until a CMC key is
configured) all market data comes from fixtures/scenarios.json and is
SYNTHETIC — the harness says so on the first line.
"""
import re
import sys

from cmc_client import CMCClient, BudgetExceeded, EndpointUnavailable, usd_quote_of
from reasoner import answer_question, detect_language, reason


def extract_symbol(client: CMCClient, text: str):
    """Find a resolvable symbol/name in free text using the CMC map."""
    if not text:
        return None
    for token in re.findall(r"[A-Za-z]{2,12}", text):
        entry = client.resolve(token)
        if entry:
            return entry["symbol"]
    entry = client.resolve(text.strip())
    return entry["symbol"] if entry else None


def movers_text(client: CMCClient, language: str) -> str:
    """Deterministic /movers listing (reasoned one-liners are a bot-layer
    nicety; the harness prints the computed table the bot would reason over)."""
    payload = client.get_listings(100)
    rows = []
    for c in payload.get("data", []):
        q = usd_quote_of(c)
        if q.get("percent_change_24h") is not None:
            rows.append((c["symbol"], c.get("cmc_rank"),
                         q["percent_change_24h"], q.get("volume_change_24h")))
    gainers = sorted([r for r in rows if r[2] > 0],
                     key=lambda r: r[2], reverse=True)[:5]
    losers = sorted([r for r in rows if r[2] < 0],
                    key=lambda r: r[2])[:5]
    head = "Penggerak terbesar 24h (top-100 market cap):" if language == "id" \
        else "Top movers 24h (top-100 by market cap):"
    lines = [head, "Gainers:"]
    lines += [f"  {s} (#{r}) {p:+.1f}%  vol {v:+.1f}%" for s, r, p, v in gainers]
    lines.append("Losers:")
    lines += [f"  {s} (#{r}) {p:+.1f}%  vol {v:+.1f}%" for s, r, p, v in losers]
    return "\n".join(lines)


def main(argv):
    client = CMCClient()
    args = [a for a in argv if not a.startswith("--")]
    if "--movers" in argv:
        print(f"[mode: {client.mode}]")
        try:
            print(movers_text(client, "en"))
        except BudgetExceeded as e:
            print(f"budget: {e}")
            return 3
        return 0

    question = " ".join(args).strip()
    if not question:
        print(__doc__)
        return 2
    symbol = extract_symbol(client, question)
    if not symbol:
        print(f"[mode: {client.mode}] Maaf/Sorry — token tidak dikenal dari teks: {question!r}")
        return 2
    print(f"[mode: {client.mode} | symbol: {symbol} | credits today: {client.credits_today()}]")
    try:
        result = answer_question(client, symbol, question)
    except BudgetExceeded as e:
        print(f"Budget data hari ini habis: {e}")
        return 3
    except EndpointUnavailable as e:
        print(f"Endpoint tidak tersedia: {e}")
        return 4
    except RuntimeError as e:
        # e.g. Groq 429 rate limit — honest busy message, never a fake answer.
        print(f"Otak penalar lagi sibuk/gagal: {e}\nCoba lagi sebentar ya.")
        return 5
    print(result["answer"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
