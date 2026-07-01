# Trading Bot — Binance Futures Testnet (USDT-M)

A simplified Python CLI trading bot that places **Market** and **Limit** orders
(plus a bonus **Stop-Limit** type) on **Binance Futures Testnet (USDT-M)**,
built with a clean client/CLI separation, structured logging, and input
validation.

## Project Structure

```
trading_bot/
  bot/
    __init__.py
    client.py          # Binance API wrapper (Futures Testnet only)
    orders.py           # Order-building + placement logic
    validators.py        # CLI input validation
    logging_config.py    # Central logging setup
  cli.py                 # CLI entry point
  logs/
    trading_bot.log      # Generated at runtime (requests, responses, errors)
  .env.example
  requirements.txt
  README.md
```

## Setup

### 1. Get access to Binance Futures Demo Trading

Binance retired the old standalone testnet portal (testnet.binancefuture.com
with GitHub login) in favor of a unified **Demo Trading** feature tied to a
regular Binance account. No KYC is required to use Demo Trading.

- Log in (or sign up) at https://www.binance.com with a normal account.
- Go to **[More] → [Demo Trading]** (or visit https://demo.binance.com/futures directly).
- This gives you a virtual USDT futures balance to trade with — no real funds involved.

### 2. Generate API credentials

- While in Demo Trading, open **API Management**: click your account icon
  (top right) → API Management, or go directly to
  https://www.binance.com/en/my/settings/api-management
- Click **Create API** and follow the prompts (name it something like
  `trading-bot-demo`). Enable Futures trading permission; leave withdrawals
  disabled.
- Copy the **API Key** and **Secret Key** immediately — the secret is only
  shown once.

This project talks to the current Futures Demo Trading REST endpoint,
`https://demo-fapi.binance.com`, which is what these keys are scoped to.

### 3. Install dependencies
```bash
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Configure credentials
```bash
cp .env.example .env
```
Then edit `.env` and paste your Demo Trading API key/secret:
```
BINANCE_API_KEY=your_demo_api_key_here
BINANCE_API_SECRET=your_demo_api_secret_here
```
Credentials are loaded automatically via `python-dotenv` when `cli.py` runs.
They are **never** hardcoded or logged.

### 5. Sanity-check your connection
```bash
python cli.py --ping
```
This confirms your API keys and network setup work before you place a real
test order — no order side-effects, just a server-time check.

## How to Run

**Market order (BUY):**
```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

**Limit order (SELL):**
```bash
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 60000
```

**Bonus — Stop-Limit order (BUY):**
```bash
python cli.py --symbol BTCUSDT --side BUY --type STOP_LIMIT --quantity 0.01 --price 61000 --stop-price 60900
```

Each run prints:
1. An **order request summary** (symbol, side, type, quantity, price)
2. The **order response** (orderId, status, executedQty, avgPrice — where available)
3. A clear **✅ SUCCESS** or **❌ FAILURE** message

All requests, raw API responses, and errors are also written to
`logs/trading_bot.log` (rotates at 2MB, keeps 5 backups), so every run leaves
an audit trail without cluttering the console.

## Bonus Feature: Stop-Limit Orders

This project implements **Stop-Limit** as its bonus order type.

Binance Futures routes STOP orders through a separate **Algo Order** system,
which returns a differently-shaped response than MARKET/LIMIT orders
(`algoId`/`algoStatus`/`triggerPrice` instead of `orderId`/`status`/`stopPrice`).
`orders.py` detects and normalizes both response shapes so the CLI output and
logs stay consistent regardless of order type — see `place_order()` in
`bot/orders.py` for the detection logic (`is_algo_response`).

## CLI Reference

| Flag           | Required          | Notes                                  |
|----------------|--------------------|-----------------------------------------|
| `--symbol`     | Yes (unless `--ping`) | e.g. `BTCUSDT`                       |
| `--side`       | Yes                | `BUY` or `SELL`                        |
| `--type`       | Yes                | `MARKET`, `LIMIT`, or `STOP_LIMIT`     |
| `--quantity`   | Yes                | Order size, e.g. `0.01`                |
| `--price`      | LIMIT/STOP_LIMIT only | Limit price                         |
| `--stop-price` | STOP_LIMIT only    | Trigger price                          |
| `--ping`       | No                 | Connectivity/auth check, exits after   |

Invalid combinations (e.g. a `LIMIT` order with no `--price`, a malformed
symbol, a non-numeric quantity) are rejected **before** any API call is made,
with a clear error message.

## Assumptions

- **USDT-M Futures only.** The bot targets Binance's current Futures Demo
  Trading endpoint (`https://demo-fapi.binance.com`), the successor to the
  now-retired standalone testnet.
- **Symbol validation** is a lightweight regex check (`<BASE>USDT`), not a
  live lookup against `exchangeInfo` — this keeps the tool fast and dependency-light,
  at the cost of not catching a symbol that's correctly formatted but doesn't
  actually exist on the exchange (Binance's own API error handles that case).
- **LIMIT orders default to `GTC`** (Good-Til-Cancelled) time-in-force, the
  standard default for this order type.
- **STOP_LIMIT (bonus)** is implemented as Binance Futures' native `STOP`
  order type, which requires both a trigger `stopPrice` and a limit `price`.
  Its API response uses Binance's Algo Order shape (`algoId`/`algoStatus`)
  rather than the standard order shape — this is normalized in `orders.py`
  so the CLI/log output looks the same as MARKET/LIMIT orders.
- Quantity/price precision (lot size, tick size) is **not locally rounded** to
  each symbol's exchange filters — Binance's testnet API will reject
  orders that violate `LOT_SIZE`/`PRICE_FILTER`, and that rejection is
  surfaced clearly through the error-handling path rather than silently
  auto-corrected. Recommended test values (`BTCUSDT`, quantity `0.01`) are
  known to pass these filters as of testnet's current configuration.
- API credentials are expected via environment variables (`.env` file), not
  CLI flags, to avoid leaking secrets into shell history.

## Error Handling Coverage

- **Invalid input** — bad symbol format, invalid side/type, non-numeric or
  non-positive quantity/price, missing price for LIMIT/STOP_LIMIT — all
  caught in `validators.py` before any network call.
- **API errors** — order rejections (e.g. insufficient testnet balance,
  invalid symbol, filter violations) are caught via `BinanceOrderException` /
  `BinanceAPIException` and surfaced as a clean failure message + log entry.
- **Network failures** — caught via `BinanceRequestException` and reported
  distinctly from API/order errors.
- **Missing/invalid credentials** — caught at client initialization with a
  clear, actionable message.

## Sample Log Snippet

```
2026-07-01 10:20:11 | INFO     | trading_bot | Placing BUY MARKET order: 0.01 BTCUSDT @ MARKET
2026-07-01 10:20:11 | DEBUG    | trading_bot | Submitting order request: {'symbol': 'BTCUSDT', 'side': 'BUY', 'quantity': 0.01, 'type': 'MARKET'}
2026-07-01 10:20:12 | DEBUG    | trading_bot | Raw order response: {'orderId': 123456789, 'status': 'FILLED', ...}
2026-07-01 10:20:12 | INFO     | trading_bot | Order placed successfully: orderId=123456789 status=FILLED executedQty=0.01
```