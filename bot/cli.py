"""
CLI entry point for the Binance Futures Testnet trading bot.

Usage examples:
    # Market buy
    python -m bot.cli place-order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

    # Limit sell
    python -m bot.cli place-order --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 100000

    # Stop-market sell (bonus order type)
    python -m bot.cli place-order --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 95000

    # Account info
    python -m bot.cli account-info
"""

from __future__ import annotations

import os
import sys

import click

from .client import BinanceClient, BinanceAPIError
from .logging_config import setup_logging, get_logger
from .orders import OrderManager
from .validators import ValidationError

# Initialise logging early so all subsequent modules inherit the config
setup_logging()
logger = get_logger("cli")


# ── Shared context / helpers ────────────────────────────────────────────────

def _get_client(api_key: str | None, api_secret: str | None) -> BinanceClient:
    """Resolve credentials and build the client."""
    key = api_key or os.environ.get("BINANCE_TESTNET_API_KEY")
    secret = api_secret or os.environ.get("BINANCE_TESTNET_API_SECRET")
    if not key or not secret:
        click.echo(
            click.style(
                "ERROR: API credentials not provided.\n"
                "Set BINANCE_TESTNET_API_KEY and BINANCE_TESTNET_API_SECRET environment variables,\n"
                "or use the --api-key and --api-secret flags.",
                fg="red",
            ),
            err=True,
        )
        sys.exit(1)
    return BinanceClient(api_key=key, api_secret=secret)


def _print_request_summary(
    symbol: str, side: str, order_type: str, quantity: str, price: str | None, stop_price: str | None
) -> None:
    """Print a formatted summary of what is about to be placed."""
    click.echo()
    click.echo(click.style("  ── ORDER REQUEST SUMMARY ──────────────────────────", fg="cyan"))
    click.echo(f"  Symbol     : {click.style(symbol, bold=True)}")
    click.echo(f"  Side       : {click.style(side, fg='green' if side == 'BUY' else 'red', bold=True)}")
    click.echo(f"  Type       : {order_type}")
    click.echo(f"  Quantity   : {quantity}")
    if price:
        click.echo(f"  Price      : {price}")
    if stop_price:
        click.echo(f"  Stop Price : {stop_price}")
    click.echo(click.style("  ─────────────────────────────────────────────────", fg="cyan"))
    click.echo()


# ── CLI group ───────────────────────────────────────────────────────────────

@click.group()
@click.option("--api-key", envvar="BINANCE_TESTNET_API_KEY", default=None, help="Binance Testnet API key.")
@click.option("--api-secret", envvar="BINANCE_TESTNET_API_SECRET", default=None, help="Binance Testnet API secret.")
@click.option("--log-level", default="INFO", show_default=True,
              type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"], case_sensitive=False),
              help="Console log verbosity.")
@click.pass_context
def cli(ctx: click.Context, api_key: str, api_secret: str, log_level: str) -> None:
    """Binance Futures Testnet Trading Bot."""
    # Store credentials in context for sub-commands
    ctx.ensure_object(dict)
    ctx.obj["api_key"] = api_key
    ctx.obj["api_secret"] = api_secret
    # Reconfigure console log level if explicitly set
    setup_logging(log_level)


# ── place-order command ──────────────────────────────────────────────────────

@cli.command("place-order")
@click.option("--symbol",     required=True,  help="Trading pair, e.g. BTCUSDT.")
@click.option("--side",       required=True,  type=click.Choice(["BUY", "SELL"], case_sensitive=False), help="Order side.")
@click.option("--type",       "order_type",
              required=True,
              type=click.Choice(["MARKET", "LIMIT", "STOP_MARKET"], case_sensitive=False),
              help="Order type.")
@click.option("--quantity",   required=True,  help="Order quantity (e.g. 0.001).")
@click.option("--price",      default=None,   help="Limit price (required for LIMIT orders).")
@click.option("--stop-price", default=None,   help="Stop price (required for STOP_MARKET orders).")
@click.pass_context
def place_order(
    ctx: click.Context,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: str | None,
    stop_price: str | None,
) -> None:
    """Place a MARKET, LIMIT, or STOP_MARKET order on Binance Futures Testnet."""
    side = side.upper()
    order_type = order_type.upper()

    # Print what we're about to do
    _print_request_summary(symbol.upper(), side, order_type, quantity, price, stop_price)

    logger.info(
        "CLI place-order | symbol=%s side=%s type=%s quantity=%s price=%s stop_price=%s",
        symbol, side, order_type, quantity, price, stop_price,
    )

    # Resolve client
    client = _get_client(ctx.obj.get("api_key"), ctx.obj.get("api_secret"))
    manager = OrderManager(client)

    try:
        result = manager.place_order(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
    except ValidationError as exc:
        click.echo(click.style(f"\n  VALIDATION ERROR: {exc}\n", fg="yellow"), err=True)
        logger.error("Validation error: %s", exc)
        sys.exit(2)
    except BinanceAPIError as exc:
        click.echo(
            click.style(f"\n  API ERROR (code {exc.code}): {exc.message}\n", fg="red"), err=True
        )
        logger.error("BinanceAPIError: code=%s message=%s", exc.code, exc.message)
        sys.exit(3)
    except Exception as exc:
        click.echo(click.style(f"\n  UNEXPECTED ERROR: {exc}\n", fg="red"), err=True)
        logger.exception("Unexpected error: %s", exc)
        sys.exit(4)

    # Success output
    click.echo(click.style(result.summary(), fg="green"))
    click.echo(click.style("  ✓ Order placed successfully.\n", fg="green", bold=True))


# ── account-info command ─────────────────────────────────────────────────────

@cli.command("account-info")
@click.pass_context
def account_info(ctx: click.Context) -> None:
    """Display account balance and positions from Binance Futures Testnet."""
    client = _get_client(ctx.obj.get("api_key"), ctx.obj.get("api_secret"))

    click.echo(click.style("\n  Fetching account info…\n", fg="cyan"))
    logger.info("Fetching account info")

    try:
        account = client.get_account()
    except BinanceAPIError as exc:
        click.echo(click.style(f"  API ERROR (code {exc.code}): {exc.message}", fg="red"), err=True)
        sys.exit(3)
    except Exception as exc:
        click.echo(click.style(f"  ERROR: {exc}", fg="red"), err=True)
        sys.exit(4)

    # Total wallet / unrealised PnL
    total_wallet = account.get("totalWalletBalance", "N/A")
    total_upnl = account.get("totalUnrealizedProfit", "N/A")
    available = account.get("availableBalance", "N/A")

    click.echo(click.style("  ── ACCOUNT SUMMARY ───────────────────────────────", fg="cyan"))
    click.echo(f"  Total Wallet Balance : {total_wallet} USDT")
    click.echo(f"  Unrealised PnL       : {total_upnl} USDT")
    click.echo(f"  Available Balance    : {available} USDT")

    # Non-zero positions
    positions = [p for p in account.get("positions", []) if float(p.get("positionAmt", 0)) != 0]
    if positions:
        click.echo(click.style("\n  ── OPEN POSITIONS ────────────────────────────────", fg="cyan"))
        for pos in positions:
            click.echo(
                f"  {pos['symbol']:12s} | amt={pos['positionAmt']:>12s} | "
                f"entry={pos.get('entryPrice','N/A'):>12s} | "
                f"upnl={pos.get('unrealizedProfit','N/A'):>12s}"
            )
    else:
        click.echo("\n  No open positions.")

    click.echo(click.style("  ─────────────────────────────────────────────────\n", fg="cyan"))


# ── server-time command (quick connectivity check) ───────────────────────────

@cli.command("server-time")
@click.pass_context
def server_time(ctx: click.Context) -> None:
    """Print current Binance Futures Testnet server time."""
    client = _get_client(ctx.obj.get("api_key"), ctx.obj.get("api_secret"))
    import datetime
    ts = client.get_server_time()
    dt = datetime.datetime.fromtimestamp(ts / 1000, tz=datetime.timezone.utc)
    click.echo(f"\n  Server time: {dt.isoformat()}\n")


# ── entry-point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    cli(obj={})
