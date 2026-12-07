#!/usr/bin/env python3
"""WhyMove — Telegram bot layer (long polling; no webhook/domain needed).

Two credential routes for the Bot API:

1. Direct token: TELEGRAM_BOT_TOKEN in secrets.env next to this file
   (mode 0600, gitignored) or from the environment. The token is NEVER
   printed, logged, or hardcoded.
2. Connector: WHYMOVE_VIA_CONNECTOR=1 routes every Bot API call through
   the custom.telegram-bot connector helper (tg.py), which places an
   hsurr: surrogate in the /bot<token>/ path segment. NOTE (2026-11-28):
   this route is wired but currently FAILS verification — Telegram
   answers 404, and control tests show the path-segment surrogate
   reaches Telegram unswapped. See BUILD-LOG.md before relying on it.

If neither route is configured, the bot refuses politely and exits — the
CLI harness (cli.py) is the test path in the meantime.

Handlers: free-form message / /why <symbol> / /movers / /start / /help,
per-user 10 s cooldown, bilingual ID/EN replies (DESIGN.md sections 4-6).
"""
import os
import re
import sys
import time

import requests

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from cmc_client import CMCClient, BudgetExceeded, EndpointUnavailable, _load_secrets_env  # noqa: E402
from cli import extract_symbol, movers_text  # noqa: E402
from reasoner import answer_question, detect_language  # noqa: E402

API = "https://api.telegram.org/bot{token}/{method}"


def clean_for_telegram(text):
    """Render reasoner output as clean plain text for Telegram.

    The reasoner emits Markdown-style **bold** and 【field】 citation
    markers (kept in the CLI/repo surface for traceability). The bot
    sends plain text, so strip the asterisks and the citation brackets
    here — the figures themselves stay in the sentences.
    """
    text = re.sub(r"【[^】]*】", "", text)
    # Half-width bracket citations carrying field names, if the model
    # emits them instead of the lenticular-bracket form.
    text = re.sub(r"\[[^\]]*(?:percent|volume|dominance|fear_greed|token|market_context|attention)[^\]]*\]", "", text)
    # Numeric echo artifacts: a signed number (or signed pair) glued
    # directly onto a percentage, e.g. "+40.8%-3.14, +40.8." — the model
    # sometimes appends raw values after the figure it already stated.
    text = re.sub(r"(\d(?:\.\d+)?%)[-+]\d+(?:\.\d+)?, [-+]\d+(?:\.\d+)?", r"\1", text)
    text = re.sub(r"(\d(?:\.\d+)?%)[-+]\d+(?:\.\d+)?(?=[.,])", r"\1", text)
    text = text.replace("**", "")
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()
COOLDOWN_S = 10
TG_HELPER = os.path.expanduser(
    "~/workspace/custom-connectors/custom.telegram-bot/bin/tg.py")

HELP = {
    "id": ("Aku WhyMove — tanya kenapa sebuah token bergerak, aku jawab dari data "
           "CoinMarketCap (bukan sekadar harga).\n"
           "Contoh: `kenapa SOL naik?` atau /why BTC\n"
           "/movers — penggerak terbesar 24 jam\n"
           "Aku alat analisis data, bukan penasihat keuangan — tidak ada saran beli/jual di sini."),
    "en": ("I'm WhyMove — ask why a token moved and I answer from CoinMarketCap "
           "data (not just the price).\n"
           "Try: `why did SOL pump?` or /why BTC\n"
           "/movers — biggest movers of the last 24h\n"
           "I'm a data-analysis tool, not a financial adviser — no buy/sell calls here."),
}


def load_token():
    env = _load_secrets_env()
    return os.environ.get("TELEGRAM_BOT_TOKEN") or env.get("TELEGRAM_BOT_TOKEN")


def connector_call(method, **params):
    """One Bot API call through the custom.telegram-bot connector helper.

    Returns the parsed Telegram payload on ok=true; raises RuntimeError
    with Telegram's own description otherwise. The helper never exposes
    the token (or the surrogate URL) to this process.
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location("tg_helper", TG_HELPER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    poll = int(params.get("timeout", 0)) if method == "getUpdates" else 0
    status, payload = module.call_method(method, params,
                                         http_timeout=poll + 45)
    if status == 200 and isinstance(payload, dict) and payload.get("ok"):
        return payload
    description = payload.get("description") if isinstance(payload, dict) else None
    raise RuntimeError(f"Telegram {method} failed ({status}): "
                       f"{description or 'unexpected response'}")


class Bot:
    def __init__(self, token, transport=None):
        self.token = token
        self.transport = transport  # callable(method, **params) -> payload
        self.client = CMCClient()
        self.offset = 0
        self.last_reply = {}  # user_id -> timestamp

    def call(self, method, **params):
        if self.transport is not None:
            return self.transport(method, **params)
        r = requests.post(API.format(token=self.token, method=method),
                          json=params, timeout=40)
        r.raise_for_status()
        return r.json()

    def send(self, chat_id, text):
        # Telegram hard limit is 4096 chars; our answers target ~180 words.
        self.call("sendMessage", chat_id=chat_id, text=clean_for_telegram(text)[:4000])

    def handle(self, msg):
        chat_id = msg["chat"]["id"]
        user_id = (msg.get("from") or {}).get("id", chat_id)
        text = (msg.get("text") or "").strip()
        if not text:
            return
        lang = detect_language(text)
        now = time.time()
        if now - self.last_reply.get(user_id, 0) < COOLDOWN_S and not text.startswith("/start"):
            return  # cooldown: silently drop floods (DESIGN R4/R6)
        self.last_reply[user_id] = now

        low = text.lower()
        if low.startswith(("/start", "/help")):
            self.send(chat_id, HELP[lang])
            return
        if low.startswith("/movers"):
            try:
                self.send(chat_id, movers_text(self.client, lang))
            except BudgetExceeded:
                self.send(chat_id, "Budget data hari ini sudah habis — coba lagi besok ya."
                          if lang == "id" else
                          "Today's data budget is used up — try again tomorrow.")
            return
        query = text[4:].strip() if low.startswith("/why") else text
        symbol = extract_symbol(self.client, query)
        if not symbol:
            self.send(chat_id,
                      "Token-nya belum kukenali — coba simbolnya saja, mis. BTC."
                      if lang == "id" else
                      "I don't recognise that token yet — try just the symbol, e.g. BTC.")
            return
        try:
            result = answer_question(self.client, symbol, query)
            try:
                with open(os.path.join(BASE_DIR, "bot-raw.log"), "a") as f:
                    f.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} {symbol} ===\n")
                    f.write(result["answer"])
            except OSError:
                pass  # raw log is diagnostics only; never block a reply
            self.send(chat_id, result["answer"])
        except BudgetExceeded:
            self.send(chat_id, "Budget data hari ini sudah habis — coba lagi besok ya."
                      if lang == "id" else
                      "Today's data budget is used up — try again tomorrow.")
        except EndpointUnavailable:
            self.send(chat_id, "Sebagian data CMC lagi tidak tersedia — coba sebentar lagi."
                      if lang == "id" else
                      "Some CMC data is unavailable right now — try again shortly.")
        except Exception:
            self.send(chat_id, "Lagi ada gangguan — coba lagi sebentar ya."
                      if lang == "id" else
                      "Something glitched — try again in a moment.")

    def run(self):
        print(f"WhyMove bot polling… (CMC mode: {self.client.mode})")
        while True:
            try:
                resp = self.call("getUpdates", offset=self.offset, timeout=30)
                for upd in resp.get("result", []):
                    self.offset = upd["update_id"] + 1
                    msg = upd.get("message")
                    if msg:
                        self.handle(msg)
            except Exception as error:  # transport or Telegram-side failure
                print(f"poll error: {error} — retrying in 5 s")
                time.sleep(5)


def probe_connector():
    """Bounded health check of the connector route: getMe + one poll."""
    ok = True
    try:
        me = connector_call("getMe")
        bot = me.get("result") or {}
        print(f"getMe OK: @{bot.get('username')} (id {bot.get('id')})")
    except Exception as error:
        ok = False
        print(f"getMe FAILED: {error}")
    try:
        resp = connector_call("getUpdates", timeout=0)
        print(f"getUpdates OK: {len(resp.get('result', []))} update(s) pending")
    except Exception as error:
        ok = False
        print(f"getUpdates FAILED: {error}")
    return 0 if ok else 1


def main():
    if "--probe" in sys.argv:
        return probe_connector()
    token = load_token()
    if token:
        Bot(token).run()
        return 0
    if os.environ.get("WHYMOVE_VIA_CONNECTOR") == "1":
        print("WhyMove bot polling via custom.telegram-bot connector…")
        Bot(None, transport=connector_call).run()
        return 0
    print("WhyMove bot: belum ada jalur kredensial Telegram, jadi bot belum bisa jalan.\n"
          "Pilih satu:\n"
          "  a) Token langsung: simpan TELEGRAM_BOT_TOKEN di secrets.env\n"
          "     (dari BotFather, lihat secrets.env.example), atau\n"
          "  b) Konektor: WHYMOVE_VIA_CONNECTOR=1 python3 bot.py — lewat\n"
          "     custom.telegram-bot (saat ini GAGAL verifikasi, lihat BUILD-LOG.md).\n"
          "Sementara itu, jalur ujinya adalah CLI:  python3 cli.py \"kenapa BTC naik?\"")
    return 0


if __name__ == "__main__":
    sys.exit(main())
