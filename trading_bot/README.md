# Binance Futures Testnet Trading Bot

A clean, structured Python CLI application for placing orders on the
[Binance Futures Testnet](https://testnet.binancefuture.com) (USDT-M perpetual contracts).

---

## Features

| Feature | Detail |
|---|---|
| Order types | `MARKET`, `LIMIT`, `STOP_MARKET` (bonus) |
| Sides | `BUY` and `SELL` |
| CLI | `argparse` with full validation and helpful error messages |
| Logging | Rotating file log (`DEBUG`) + console (`INFO`); signatures always redacted |
| Error handling | Typed exceptions for API errors, network failures, and invalid input |
| Structure | Separate layers: CLI → orders → client (no cross-layer leakage) |

---

## Project structure

```
trading_bot/
  bot/
    __init__.py
    client.py          # HMAC signing, HTTP, error handling
    orders.py          # Order placement logic + OrderResult dataclass
    validators.py      # Pure input validation — no network calls
    logging_config.py  # Rotating file + console handler setup
  cli.py               # argparse entry point
  README.md
  requirements.txt
  logs/
    trading_bot.log    # Live log (auto-created on first run)
    market_order.log   # Sample MARKET order log (deliverable)
    limit_order.log    # Sample LIMIT order log (deliverable)
```

---

## Setup

### 1. Get Testnet credentials

1. Go to [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in (or register with a GitHub / Google account — no KYC required) or you can create a demo account.
3. Navigate to **API Management** → generate a new key pair  (for demo account navigate to profile icon then go to demo trading api → generate a new key pair )
4. Copy your **API Key** and **Secret Key**

### 2. Clone / download the project

```bash
git clone <your-repo-url>
cd trading_bot
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

Requires **Python 3.8+**. No `python-binance` — pure `requests` for full transparency.

### 4. Set credentials

Create a `.env` file in the project root:

```dotenv
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here
```

Or export them directly:

```bash
export BINANCE_API_KEY=your_testnet_api_key_here
export BINANCE_API_SECRET=your_testnet_api_secret_here
```

> ⚠️ Never commit your `.env` file. Add it to `.gitignore`.

---

## How to run

### Market order

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

```
══════════════════════════════════════════════
  ORDER REQUEST
══════════════════════════════════════════════
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.001
──────────────────────────────────────────────

  ORDER RESPONSE
──────────────────────────────────────────────
  Order ID       : 3518704941
  Client OID     : x-testnet-001
  Symbol         : BTCUSDT
  Side           : BUY
  Type           : MARKET
  Status         : FILLED
  Executed Qty   : 0.001
  Avg Price      : 67432.10
──────────────────────────────────────────────

  ✓  Order placed successfully.
```

---

### Limit order

```bash
python cli.py --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3500
```

> A `LIMIT` order placed away from the market will show `status: NEW` (resting on the book).

---

### Stop-market order *(bonus)*

```bash
python cli.py --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 60000
```

> `STOP_MARKET` triggers a market sell if the mark price drops to `--stop-price`. Useful for stop-loss protection.

---

### Optional flags

| Flag | Default | Description |
|---|---|---|
| `--tif GTC\|IOC\|FOK` | `GTC` | Time-in-force for LIMIT orders |
| `--log-level DEBUG\|INFO\|WARNING\|ERROR` | `INFO` | Console verbosity (file always logs DEBUG) |

---

### View help

```bash
python cli.py --help
```

---

## Validation rules

| Argument | Rule |
|---|---|
| `--symbol` | Non-empty, alphanumeric, min 5 chars; normalised to uppercase |
| `--side` | Must be `BUY` or `SELL` (case-insensitive) |
| `--type` | Must be `MARKET`, `LIMIT`, or `STOP_MARKET` (case-insensitive) |
| `--quantity` | Positive finite float; rejects zero, negative, or non-numeric |
| `--price` | Required and positive for `LIMIT`; forbidden for `MARKET` |
| `--stop-price` | Required and positive for `STOP_MARKET` |

---

## Logging

| Destination | Level | Content |
|---|---|---|
| `logs/trading_bot.log` | `DEBUG` | Every API request & response, errors with full detail |
| Console (stdout/stderr) | `INFO` | Order events, errors; no noise |

Log format:
```
2024-11-14 12:34:56 | DEBUG    | bot.client           | → REQUEST  POST /fapi/v1/order  params={...}
2024-11-14 12:34:56 | DEBUG    | bot.client           | ← RESPONSE POST /fapi/v1/order  status=200  body={...}
2024-11-14 12:34:56 | INFO     | bot.orders           | MARKET order result: orderId=... status=FILLED ...
```

API signatures are **always redacted** (`***`) in log output.

The log file rotates at 1 MB with 3 backups (`trading_bot.log.1`, `.2`, `.3`).

---

## Error handling

| Scenario | Behaviour |
|---|---|
| Invalid CLI input | Clear `[✗ Invalid input: ...]` message, exit code 1 |
| Missing credentials | Lists the missing env vars and instructions, exit code 1 |
| Binance API error (4xx/5xx) | Shows Binance error code + message, logs full body |
| Network failure / timeout | Friendly network error message, full exception logged |
| Unexpected exception | Generic message printed, full traceback in log file |

---

## Assumptions

1. **Testnet only** — the base URL is hardcoded to `https://testnet.binancefuture.com`. To use mainnet, change `TESTNET_BASE_URL` in `bot/client.py` and exercise extreme caution.
2. **USDT-M perpetuals** — the bot targets the `/fapi/v1/order` endpoint (USDT-margined futures). Coin-margined (`dapi`) contracts are not supported.
3. **Quantity precision** — quantities are formatted to 8 decimal places with trailing zeros stripped. Binance enforces per-symbol `LOT_SIZE` filters; if your quantity violates a symbol's step size, Binance will return a `-1111` error. Adjust quantity accordingly.
4. **`timeInForce`** defaults to `GTC` for LIMIT orders. Override with `--tif IOC` or `--tif FOK`.
5. **`python-dotenv` is optional** — if not installed, the bot falls back to reading environment variables directly. The package is listed in `requirements.txt` for convenience.

---

## Running the tests

```bash
# All tests are inline Python assertions — no test framework required
python -m pytest tests/  # if you add a tests/ directory
# Or run the validation smoke test directly:
python -c "from bot.validators import validate_order_args; print(validate_order_args('BTCUSDT','BUY','MARKET','0.001'))"
```
