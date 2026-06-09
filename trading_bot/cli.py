#!/usr/bin/env python3
"""
cli.py — Command-line entry point for the Binance Futures Testnet trading bot.

Usage examples
--------------
# Market buy
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# Limit sell
python cli.py --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3500

# Stop-market (bonus)
python cli.py --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 60000

API credentials are read from environment variables or a .env file:
    BINANCE_API_KEY
    BINANCE_API_SECRET
"""

from __future__ import annotations

import argparse
import os
import sys

# Load .env before anything else so env vars are available immediately.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv is optional; user may export vars manually

from bot.client import BinanceAPIError, BinanceClient, BinanceNetworkError
from bot.logging_config import setup_logging
from bot.orders import OrderResult, place_limit_order, place_market_order, place_stop_market_order
from bot.validators import validate_order_args

import logging

logger = logging.getLogger(__name__)



# Argument parsing


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Place orders on Binance Futures Testnet (USDT-M).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
  python cli.py --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3500
  python cli.py --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 60000
        """,
    )

    parser.add_argument(
        "--symbol", required=True,
        metavar="SYMBOL",
        help="Trading pair, e.g. BTCUSDT",
    )
    parser.add_argument(
        "--side", required=True,
        metavar="SIDE",
        help="BUY or SELL",
    )
    parser.add_argument(
        "--type", required=True,
        dest="order_type",
        metavar="TYPE",
        help="Order type: MARKET | LIMIT | STOP_MARKET",
    )
    parser.add_argument(
        "--quantity", required=True,
        metavar="QTY",
        help="Order quantity in base asset units, e.g. 0.001",
    )
    parser.add_argument(
        "--price",
        metavar="PRICE",
        default=None,
        help="Limit price (required for LIMIT orders)",
    )
    parser.add_argument(
        "--stop-price",
        dest="stop_price",
        metavar="STOP_PRICE",
        default=None,
        help="Stop trigger price (required for STOP_MARKET orders)",
    )
    parser.add_argument(
        "--tif",
        dest="time_in_force",
        metavar="TIF",
        default="GTC",
        help="Time-in-force for LIMIT orders: GTC (default) | IOC | FOK",
    )
    parser.add_argument(
        "--log-level",
        dest="log_level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Console log level (default: INFO). File always logs at DEBUG.",
    )

    return parser



# Output formatting


SEPARATOR = "─" * 46


def print_order_request(args: dict) -> None:
    print(f"\n{'═' * 46}")
    print("  ORDER REQUEST")
    print(f"{'═' * 46}")
    print(f"  Symbol     : {args['symbol']}")
    print(f"  Side       : {args['side']}")
    print(f"  Type       : {args['order_type']}")
    print(f"  Quantity   : {args['quantity']}")
    if args.get("price") is not None:
        print(f"  Price      : {args['price']}")
    if args.get("stop_price") is not None:
        print(f"  Stop Price : {args['stop_price']}")
    print(SEPARATOR)


def print_order_response(result: OrderResult) -> None:
    print("\n  ORDER RESPONSE")
    print(SEPARATOR)
    print(f"  Order ID       : {result.order_id}")
    print(f"  Client OID     : {result.client_order_id}")
    print(f"  Symbol         : {result.symbol}")
    print(f"  Side           : {result.side}")
    print(f"  Type           : {result.order_type}")
    print(f"  Status         : {result.status}")

    if result.executed_qty not in (None, "0", "0.00000000"):
        print(f"  Executed Qty   : {result.executed_qty}")

    if result.avg_price not in (None, "0", "0.00000000"):
        print(f"  Avg Price      : {result.avg_price}")
    elif result.price not in (None, "0", "0.00000000"):
        print(f"  Limit Price    : {result.price}")

    if result.stop_price not in (None, "0", "0.00000000"):
        print(f"  Stop Price     : {result.stop_price}")

    print(SEPARATOR)


def print_success() -> None:
    print("\n  ✓  Order placed successfully.\n")


def print_error(message: str) -> None:
    print(f"\n  ✗  {message}\n", file=sys.stderr)



# Credential loading


def load_credentials() -> tuple[str, str]:
    """
    Read API key and secret from environment variables.
    Raises SystemExit with a helpful message if either is missing.
    """
    api_key = os.getenv("BINANCE_API_KEY", "").strip()
    api_secret = os.getenv("BINANCE_API_SECRET", "").strip()

    missing = []
    if not api_key:
        missing.append("BINANCE_API_KEY")
    if not api_secret:
        missing.append("BINANCE_API_SECRET")

    if missing:
        print_error(
            f"Missing environment variable(s): {', '.join(missing)}.\n"
            "  Set them in a .env file or export them before running:\n"
            "    export BINANCE_API_KEY=your_key\n"
            "    export BINANCE_API_SECRET=your_secret"
        )
        sys.exit(1)

    return api_key, api_secret



# Main


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # Boot logging before anything else
    console_level = getattr(logging, args.log_level.upper(), logging.INFO)
    setup_logging(console_level=console_level)

    logger.debug("CLI args: %s", vars(args))

    # --- Validate inputs ---
    try:
        cleaned = validate_order_args(
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
        )
    except ValueError as exc:
        print_error(f"Invalid input: {exc}")
        logger.error("Validation error: %s", exc)
        sys.exit(1)

    print_order_request(cleaned)

    # --- Load credentials ---
    api_key, api_secret = load_credentials()
    client = BinanceClient(api_key=api_key, api_secret=api_secret)

    # --- Place order ---
    try:
        if cleaned["order_type"] == "MARKET":
            result = place_market_order(
                client=client,
                symbol=cleaned["symbol"],
                side=cleaned["side"],
                quantity=cleaned["quantity"],
            )

        elif cleaned["order_type"] == "LIMIT":
            result = place_limit_order(
                client=client,
                symbol=cleaned["symbol"],
                side=cleaned["side"],
                quantity=cleaned["quantity"],
                price=cleaned["price"],
                time_in_force=args.time_in_force.upper(),
            )

        elif cleaned["order_type"] == "STOP_MARKET":
            result = place_stop_market_order(
                client=client,
                symbol=cleaned["symbol"],
                side=cleaned["side"],
                quantity=cleaned["quantity"],
                stop_price=cleaned["stop_price"],
            )

        else:
            # Unreachable due to validator, but guarded for safety
            print_error(f"Unhandled order type: {cleaned['order_type']}")
            sys.exit(1)

    except BinanceAPIError as exc:
        print_error(f"Binance API error (code {exc.code}): {exc.message}")
        logger.error("BinanceAPIError: code=%s message=%s", exc.code, exc.message)
        sys.exit(1)

    except BinanceNetworkError as exc:
        print_error(f"Network error: {exc}")
        logger.error("BinanceNetworkError: %s", exc)
        sys.exit(1)

    except Exception as exc:  # noqa: BLE001
        print_error(f"Unexpected error: {exc}")
        logger.exception("Unexpected error during order placement")
        sys.exit(1)

    # --- Display result ---
    print_order_response(result)
    print_success()


if __name__ == "__main__":
    main()
