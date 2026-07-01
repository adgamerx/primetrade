# Binance Futures Testnet Trading Bot

A clean, structured Python CLI application for placing orders on the **Binance Futures Testnet (USDT-M)**.

---

## Features

| Feature | Detail |
|---|---|
| Order types | MARKET, LIMIT, STOP_MARKET (bonus) |
| Sides | BUY, SELL |
| CLI | `click`-based with validation messages |
| Logging | Rotating file log (`logs/trading_bot.log`) + console |
| Error handling | Validation errors, API errors, network failures |
| Credentials | Environment variables or CLI flags |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance REST client (signing, retries, logging)
│   ├── orders.py          # Order placement logic + response parsing
│   ├── validators.py      # Input validation (symbol, side, type, qty, price)
│   ├── logging_config.py  # Rotating file + console logging setup
│   └── cli.py             # Click CLI entry point
├── logs/                  # Created automatically at runtime
│   └── trading_bot.log
├── main.py                # Convenience entry point
├── requirements.txt
├── .env.example
└── README.md
```

---

## Setup

### 1. Get Testnet Credentials

1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in with your GitHub account
3. Go to **API Key** and generate a key pair
4. Copy your **API Key** and **Secret Key**

### 2. Install Dependencies

```bash
# Create and activate a virtual environment (recommended)
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure Credentials

**Option A — `.env` file (recommended)**

```bash
cp .env.example .env
# Edit .env and fill in your keys
```

```env
BINANCE_TESTNET_API_KEY=your_api_key_here
BINANCE_TESTNET_API_SECRET=your_api_secret_here
```

**Option B — Environment variables**

```bash
# Windows CMD
set BINANCE_TESTNET_API_KEY=your_key
set BINANCE_TESTNET_API_SECRET=your_secret

# Windows PowerShell
$env:BINANCE_TESTNET_API_KEY="your_key"
$env:BINANCE_TESTNET_API_SECRET="your_secret"

# macOS / Linux
export BINANCE_TESTNET_API_KEY=your_key
export BINANCE_TESTNET_API_SECRET=your_secret
```

**Option C — CLI flags**

```bash
python main.py --api-key YOUR_KEY --api-secret YOUR_SECRET place-order ...
```

---

## Usage

All commands can be run via `python main.py` or `python -m bot.cli`.

### Place a MARKET order

```bash
# Buy 0.001 BTC at market price
python main.py place-order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# Sell 0.001 BTC at market price
python main.py place-order --symbol BTCUSDT --side SELL --type MARKET --quantity 0.001
```

### Place a LIMIT order

```bash
# Buy 0.001 BTC with a limit price of 50000 USDT
python main.py place-order --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.001 --price 50000

# Sell 0.001 BTC with a limit price of 100000 USDT
python main.py place-order --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 100000
```

### Place a STOP_MARKET order (bonus)

```bash
# Sell 0.001 BTC when price drops to 90000 (stop-loss)
python main.py place-order --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 90000
```

### Account Information

```bash
python main.py account-info
```

### Server Time (connectivity check)

```bash
python main.py server-time
```

### Verbose debug logging

```bash
python main.py --log-level DEBUG place-order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

---

## Example Output

**MARKET BUY**

```
  ── ORDER REQUEST SUMMARY ──────────────────────────
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.001
  ─────────────────────────────────────────────────

──────────────────────────────────────────────────
  ORDER PLACED SUCCESSFULLY
──────────────────────────────────────────────────
  Order ID       : 3799545280
  Client Order ID: web_xxxxxxxxxxxxxxxx
  Symbol         : BTCUSDT
  Side           : BUY
  Type           : MARKET
  Status         : FILLED
  Original Qty   : 0.001
  Executed Qty   : 0.001
  Avg Fill Price : 97523.10
──────────────────────────────────────────────────
  ✓ Order placed successfully.
```

**LIMIT SELL**

```
  ── ORDER REQUEST SUMMARY ──────────────────────────
  Symbol     : BTCUSDT
  Side       : SELL
  Type       : LIMIT
  Quantity   : 0.001
  Price      : 100000
  ─────────────────────────────────────────────────

──────────────────────────────────────────────────
  ORDER PLACED SUCCESSFULLY
──────────────────────────────────────────────────
  Order ID       : 3799545281
  Client Order ID: web_xxxxxxxxxxxxxxxx
  Symbol         : BTCUSDT
  Side           : SELL
  Type           : LIMIT
  Status         : NEW
  Original Qty   : 0.001
  Executed Qty   : 0.000
  Limit Price    : 100000
  Time in Force  : GTC
──────────────────────────────────────────────────
  ✓ Order placed successfully.
```

---

## Logging

All activity is logged to `logs/trading_bot.log` (auto-created). The file rotates at 5 MB, keeping 3 backups.

Log format:
```
2025-07-02 14:32:11 | INFO     | trading_bot.orders | Placing order | {'symbol': 'BTCUSDT', 'side': 'BUY', 'type': 'MARKET', 'quantity': '0.001'}
2025-07-02 14:32:12 | INFO     | trading_bot.orders | Order response | orderId=3799545280 symbol=BTCUSDT status=FILLED executedQty=0.001 avgPrice=97523.10000
2025-07-02 14:32:12 | DEBUG    | trading_bot.client | Response | status=200 url=https://testnet.binancefuture.com/fapi/v1/order body={...}
```

---

## Validation Examples

```bash
# Missing price for LIMIT order → clear error message
python main.py place-order --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.001
# VALIDATION ERROR: Price is required for LIMIT orders.

# Invalid side
python main.py place-order --symbol BTCUSDT --side LONG --type MARKET --quantity 0.001
# Error: Invalid value for '--side': 'LONG' is not one of 'BUY', 'SELL'.

# Zero quantity
python main.py place-order --symbol BTCUSDT --side BUY --type MARKET --quantity 0
# VALIDATION ERROR: Quantity must be greater than zero, got 0.
```

---

## Assumptions

- All orders are placed on **Binance Futures Testnet** (`https://testnet.binancefuture.com`), not the live exchange.
- LIMIT orders use **GTC** (Good Till Cancelled) time-in-force by default.
- The bot does not manage open positions or cancel orders — order placement only.
- Quantity precision must match the symbol's `LOT_SIZE` filter on the testnet; use values accepted by the testnet (e.g., `0.001` for BTCUSDT).

---

## Dependencies

| Package | Version | Purpose |
|---|---|---|
| `requests` | 2.32.3 | HTTP client |
| `urllib3` | 2.2.3 | Retry/connection pooling |
| `click` | 8.1.8 | CLI framework |
| `python-dotenv` | 1.0.1 | `.env` file loading |
