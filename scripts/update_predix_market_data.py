#!/usr/bin/env python3
"""Build a same-origin daily market-data cache for PREDIX VISION."""
import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

TICKERS = [
    "005930.KS", "000660.KS", "005380.KS", "TSLA", "SPCX",
    "AAPL", "NVDA", "MSFT", "AMZN", "GOOGL", "META",
    "066570.KS", "006400.KS", "012450.KS", "329180.KS",
    "034020.KS", "105560.KS", "055550.KS", "017670.KS",
    "030200.KS", "028260.KS", "AVGO", "AMD", "TSM",
    "BRK-B", "JPM", "WMT", "NFLX", "ORCL", "QCOM",
    "SAP", "INTC", "DIS", "KO", "NKE",
]
OUTPUT = Path("predix-vision/data/market-data.json")


def fetch_symbol(ticker):
    encoded = urllib.parse.quote(ticker, safe="")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?range=10y&interval=1d"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 PREDIX-VISION-market-cache/1.0",
            "Accept": "application/json",
        },
    )
    last_error = "unknown error"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.loads(response.read().decode("utf-8"))
            chart = payload.get("chart", {})
            if chart.get("error"):
                raise RuntimeError(chart["error"].get("description", "Yahoo Finance error"))
            result = (chart.get("result") or [None])[0]
            if not result:
                raise RuntimeError("No chart result")
            timestamps = result.get("timestamp") or []
            quote = (result.get("indicators", {}).get("quote") or [{}])[0]
            closes = quote.get("close") or []
            volumes = quote.get("volume") or []
            rows = [
                (int(ts), float(close), int(volumes[i] or 0) if i < len(volumes) else 0)
                for i, (ts, close) in enumerate(zip(timestamps, closes))
                if close is not None
            ]
            if len(rows) < 30:
                raise RuntimeError(f"Too few daily records: {len(rows)}")
            return {
                "timestamp": [row[0] for row in rows],
                "close": [round(row[1], 6) for row in rows],
                "volume": [row[2] for row in rows],
            }
        except Exception as exc:
            last_error = str(exc)
            if attempt < 2:
                time.sleep(2 ** attempt)
    raise RuntimeError(last_error)


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    symbols, errors = {}, {}
    for index, ticker in enumerate(TICKERS, start=1):
        try:
            symbols[ticker] = fetch_symbol(ticker)
            print(f"[{index}/{len(TICKERS)}] {ticker}: {len(symbols[ticker]['timestamp'])} records")
        except Exception as exc:
            errors[ticker] = str(exc)
            print(f"[{index}/{len(TICKERS)}] {ticker}: FAILED: {exc}")
        if index < len(TICKERS):
            time.sleep(0.7)

    payload = {
        "schema": 1,
        "provider": "Yahoo Finance chart endpoint",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "symbols": symbols,
        "errors": errors,
    }
    OUTPUT.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print(f"Saved {len(symbols)}/{len(TICKERS)} symbols to {OUTPUT}")
    if not symbols:
        raise SystemExit("No market data could be collected; refusing to publish an empty cache.")


if __name__ == "__main__":
    main()
