#!/usr/bin/env python3
"""WhyMove — CoinMarketCap Pro API client (the ONLY module that talks to CMC).

Modes:
  - FIXTURE mode: active when env CMC_FIXTURE=1 OR no API key is configured.
    Serves recorded CMC-shaped JSON from fixtures/scenarios.json. Costs are
    simulated from each fixture's status.credit_count so the budget ledger
    behaves the same as in live mode.
  - LIVE mode: CMC_FIXTURE unset/0 AND a key is available (env CMC_API_KEY,
    or CMC_API_KEY inside secrets.env next to this file). Key is sent in the
    X-CMC_PRO_API_KEY header. The key is never printed or logged.

Responsibilities (DESIGN.md section 4):
  - Response cache with TTLs matched to CMC's own refresh cadence.
  - Daily credit-budget ledger (credit_ledger.json, gitignored) fed from each
    response's status.credit_count; soft daily cap -> BudgetExceeded.
  - Live mode: exponential backoff on HTTP 429; on HTTP 403 (plan gate) the
    endpoint family is marked unavailable for the session and callers degrade
    gracefully (the signal is reported as missing, never fabricated).
"""
import json
import os
import time
import urllib.error
import urllib.request
from datetime import date

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FIXTURE_PATH = os.path.join(BASE_DIR, "fixtures", "scenarios.json")
LEDGER_PATH = os.path.join(BASE_DIR, "credit_ledger.json")
SECRETS_PATH = os.path.join(BASE_DIR, "secrets.env")
API_BASE = "https://pro-api.coinmarketcap.com"

# TTLs (seconds) matched to CMC refresh cadence — DESIGN.md section 4.
TTLS = {
    "quotes": 60,
    "listings": 300,
    "global_metrics": 300,
    "trending": 600,
    "fear_greed": 900,
    "altcoin_season": 900,
    "map": 86400,
}

DAILY_CREDIT_CAP = int(os.environ.get("CMC_DAILY_CREDIT_CAP", "5000"))


class BudgetExceeded(Exception):
    """Daily soft credit cap reached."""


class EndpointUnavailable(Exception):
    """Endpoint family plan-gated (403) or otherwise unavailable this session."""


def _load_secrets_env():
    """Minimal KEY=VALUE reader for secrets.env (never prints values)."""
    values = {}
    if os.path.exists(SECRETS_PATH):
        with open(SECRETS_PATH, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                values[k.strip()] = v.strip()
    return values


class CMCClient:
    def __init__(self):
        self._secrets = _load_secrets_env()
        self.api_key = os.environ.get("CMC_API_KEY") or self._secrets.get("CMC_API_KEY")
        fixture_forced = os.environ.get("CMC_FIXTURE", "").lower() in ("1", "true", "yes")
        self.fixture_mode = fixture_forced or not self.api_key
        self._cache = {}          # (family, key) -> (expires_at, payload)
        self._dead_families = set()  # endpoint families killed by 403 this session
        self._fixtures = None
        if self.fixture_mode:
            with open(FIXTURE_PATH, encoding="utf-8") as f:
                self._fixtures = json.load(f)

    # ------------------------------------------------------------------ util
    @property
    def mode(self):
        return "fixture" if self.fixture_mode else "live"

    def _cache_get(self, family, key):
        hit = self._cache.get((family, key))
        if hit and hit[0] > time.time():
            return hit[1]
        return None

    def _cache_put(self, family, key, payload):
        self._cache[(family, key)] = (time.time() + TTLS[family], payload)

    # ------------------------------------------------------- budget ledger
    def _ledger(self):
        if os.path.exists(LEDGER_PATH):
            try:
                with open(LEDGER_PATH, encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                return {}
        return {}

    def credits_today(self):
        return self._ledger().get(str(date.today()), {}).get("credits", 0)

    def _spend(self, credits):
        led = self._ledger()
        today = str(date.today())
        entry = led.setdefault(today, {"credits": 0, "calls": 0})
        entry["credits"] += int(credits or 0)
        entry["calls"] += 1
        with open(LEDGER_PATH, "w", encoding="utf-8") as f:
            json.dump(led, f, indent=2, sort_keys=True)

    def _check_budget(self):
        if self.credits_today() >= DAILY_CREDIT_CAP:
            raise BudgetExceeded(
                f"daily credit cap reached ({self.credits_today()}/{DAILY_CREDIT_CAP})"
            )

    # ------------------------------------------------------------- transport
    def _live_get(self, family, path, params):
        if family in self._dead_families:
            raise EndpointUnavailable(f"{family}: plan-gated earlier this session")
        url = API_BASE + path
        if params:
            from urllib.parse import urlencode
            url += "?" + urlencode(params)
        req = urllib.request.Request(url, headers={
            "X-CMC_PRO_API_KEY": self.api_key,
            "Accept": "application/json",
        })
        delay = 1.0
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < 3:
                    time.sleep(delay)
                    delay *= 2
                    continue
                if e.code == 403:
                    self._dead_families.add(family)
                    raise EndpointUnavailable(f"{family}: HTTP 403 (plan gate)") from e
                raise RuntimeError(f"CMC HTTP {e.code} on {path}") from e
        raise RuntimeError(f"CMC: retries exhausted on {path}")

    def _fetch(self, family, key, live_callable, fixture_payload):
        cached = self._cache_get(family, key)
        if cached is not None:
            return cached
        self._check_budget()
        payload = fixture_payload if self.fixture_mode else live_callable()
        self._spend((payload.get("status") or {}).get("credit_count", 1))
        self._cache_put(family, key, payload)
        return payload

    # ------------------------------------------------------------ fixture map
    def _fixture_scenario(self, symbol):
        for entry in self._fixtures["map"]:
            if entry["symbol"] == symbol.upper():
                return self._fixtures["scenarios"][entry["scenario"]]
        raise KeyError(f"no fixture scenario for symbol {symbol!r}")

    # -------------------------------------------------------------- endpoints
    def get_map(self):
        """Symbol/name -> CMC ID list. Fixture: the recorded map entries."""
        if self.fixture_mode:
            return self._fixtures["map"]
        payload = self._fetch(
            "map", "all",
            lambda: self._live_get("map", "/v1/cryptocurrency/map", {}),
            None,
        )
        return payload.get("data", [])

    def resolve(self, text):
        """Resolve free text (symbol or name) to a map entry, or None."""
        if not text:
            return None
        entries = self.get_map()
        t = text.strip().lower()
        for e in entries:
            if e["symbol"].lower() == t or e["name"].lower() == t:
                return e
        for e in entries:  # partial name match
            if t in e["name"].lower():
                return e
        return None

    def get_quotes(self, symbol):
        symbol = symbol.upper()
        if self.fixture_mode:
            payload = self._fixture_scenario(symbol)["quotes"]
            return self._fetch("quotes", symbol, None, payload)
        return self._fetch(
            "quotes", symbol,
            lambda: self._live_get("quotes", "/v3/cryptocurrency/quotes/latest",
                                   {"symbol": symbol, "convert": "USD"}),
            None,
        )

    def get_global_metrics(self, symbol=None):
        if self.fixture_mode:
            payload = self._fixture_scenario(symbol)["global_metrics"]
            return self._fetch("global_metrics", "ctx", None, payload)
        return self._fetch(
            "global_metrics", "ctx",
            lambda: self._live_get("global_metrics",
                                   "/v1/global-metrics/quotes/latest",
                                   {"convert": "USD"}),
            None,
        )

    def get_fear_greed(self, symbol=None):
        """Returns (payload, yesterday_value_or_None). Yesterday is fixture
        garnish in fixture mode; live mode returns None (separate endpoint)."""
        if self.fixture_mode:
            sc = self._fixture_scenario(symbol)
            payload = self._fetch("fear_greed", "ctx", None, sc["fear_greed"])
            return payload, sc.get("fear_greed_yesterday_value")
        payload = self._fetch(
            "fear_greed", "ctx",
            lambda: self._live_get("fear_greed", "/v3/fear-and-greed/latest", {}),
            None,
        )
        if isinstance(payload.get("data"), list):
            # v3 may return data as a one-element list; normalise to dict.
            payload = dict(payload)
            payload["data"] = payload["data"][0] if payload["data"] else {}
        return payload, None

    def get_trending(self, symbol=None):
        """Returns dict with 'in_trending_latest' (bool or None if unknown)
        and the gainers/losers payload. Plan-gated on Basic: live mode raises
        EndpointUnavailable -> callers must degrade, not crash."""
        if self.fixture_mode:
            sc = self._fixture_scenario(symbol)
            payload = self._fetch("trending", "ctx", None,
                                  sc["trending_gainers_losers"])
            return {"in_trending_latest": sc.get("in_trending_latest"),
                    "gainers_losers": payload}
        payload = self._fetch(
            "trending", "ctx",
            lambda: self._live_get(
                "trending", "/v1/cryptocurrency/trending/gainers-losers",
                {"limit": 10, "convert": "USD"}),
            None,
        )
        in_trending = None
        try:
            tl = self._live_get("trending", "/v1/cryptocurrency/trending/latest",
                                {"limit": 30, "convert": "USD"})
            ids = [c.get("id") for c in tl.get("data", [])]
            entry = self.resolve(symbol)
            in_trending = bool(entry and entry["id"] in ids)
        except EndpointUnavailable:
            in_trending = None
        return {"in_trending_latest": in_trending, "gainers_losers": payload}

    def get_listings(self, limit=100):
        if self.fixture_mode:
            return self._fetch("listings", f"top{limit}", None,
                               self._fixtures["listings"])
        return self._fetch(
            "listings", f"top{limit}",
            lambda: self._live_get("listings",
                                   "/v3/cryptocurrency/listings/latest",
                                   {"limit": limit, "convert": "USD",
                                    "sort": "market_cap"}),
            None,
        )


def quote_of(quotes_payload, symbol):
    """Pull one coin's USD quote block out of a quotes/latest payload.

    Live v3 returns data as a LIST of coin objects; the fixture shape
    (and older API shapes) key data by symbol. Handle both.
    """
    data = quotes_payload.get("data") or {}
    coin = None
    if isinstance(data, list):
        matches = [c for c in data
                   if (c.get("symbol") or "").upper() == symbol.upper()]
        if matches:
            # Several coins can share a symbol (wrapped/bridged variants);
            # the canonical one has the best (smallest) cmc_rank.
            coin = min(matches,
                       key=lambda c: c.get("cmc_rank") if c.get("cmc_rank") is not None else 10**9)
        elif data:
            coin = data[0]
    else:
        coin = data.get(symbol.upper())
        if coin is None and data:  # live API may key by id in some shapes
            coin = next(iter(data.values()))
    if coin is None:
        raise KeyError(f"no quote data for {symbol}")
    return coin, usd_quote_of(coin)


def usd_quote_of(coin):
    """Extract the USD quote block from a coin object in any API shape:
    v3 returns quote as a list of per-currency objects; older shapes key
    quote by currency code."""
    quote = coin.get("quote") or {}
    if isinstance(quote, list):
        usd = next((x for x in quote if (x.get("symbol") or "").upper() == "USD"), None)
        return usd if usd is not None else (quote[0] if quote else {})
    return quote.get("USD") or {}
