"""
Order placement logic for Binance Futures Testnet.

This module translates clean, validated Python arguments into
Binance API parameters and returns structured OrderResult objects.

It sits between cli.py (user-facing) and client.py (HTTP layer).
No argparse, no print() calls, no direct HTTP here.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from bot.client import BinanceClient

logger = logging.getLogger(__name__)


@dataclass
class OrderResult:
    """
    Structured representation of a Binance order response.
    Fields that Binance may omit (e.g. avg_price on LIMIT) default to None.
    """

    order_id: int | None = None
    client_order_id: str | None = None
    symbol: str | None = None
    side: str | None = None
    order_type: str | None = None
    status: str | None = None
    time_in_force: str | None = None
    orig_qty: str | None = None
    executed_qty: str | None = None
    avg_price: str | None = None
    price: str | None = None
    stop_price: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_response(cls, data: dict[str, Any]) -> "OrderResult":
        """Parse a Binance /fapi/v1/order response into an OrderResult."""
        return cls(
            order_id=data.get("orderId"),
            client_order_id=data.get("clientOrderId"),
            symbol=data.get("symbol"),
            side=data.get("side"),
            order_type=data.get("type"),
            status=data.get("status"),
            time_in_force=data.get("timeInForce"),
            orig_qty=data.get("origQty"),
            executed_qty=data.get("executedQty"),
            avg_price=data.get("avgPrice"),
            price=data.get("price"),
            stop_price=data.get("stopPrice"),
            raw=data,
        )


def place_market_order(client: BinanceClient, symbol: str, side: str, quantity: float) -> OrderResult:
    """
    Place a MARKET order on Binance Futures.

    Parameters
    ----------
    client   : authenticated BinanceClient instance
    symbol   : e.g. 'BTCUSDT'
    side     : 'BUY' or 'SELL'
    quantity : order size in base asset units
    """
    params: dict[str, Any] = {
        "symbol": symbol,
        "side": side,
        "type": "MARKET",
        "quantity": _format_quantity(quantity),
    }
    logger.info(
        "Placing MARKET order: symbol=%s side=%s quantity=%s",
        symbol, side, quantity,
    )
    response = client.new_order(params)
    result = OrderResult.from_response(response)
    logger.info(
        "MARKET order result: orderId=%s status=%s executedQty=%s avgPrice=%s",
        result.order_id, result.status, result.executed_qty, result.avg_price,
    )
    return result


def place_limit_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: float,
    price: float,
    time_in_force: str = "GTC",
) -> OrderResult:
    """
    Place a LIMIT order on Binance Futures.

    Parameters
    ----------
    client        : authenticated BinanceClient instance
    symbol        : e.g. 'ETHUSDT'
    side          : 'BUY' or 'SELL'
    quantity      : order size in base asset units
    price         : limit price
    time_in_force : 'GTC' (default) | 'IOC' | 'FOK'
    """
    params: dict[str, Any] = {
        "symbol": symbol,
        "side": side,
        "type": "LIMIT",
        "quantity": _format_quantity(quantity),
        "price": _format_price(price),
        "timeInForce": time_in_force,
    }
    logger.info(
        "Placing LIMIT order: symbol=%s side=%s quantity=%s price=%s tif=%s",
        symbol, side, quantity, price, time_in_force,
    )
    response = client.new_order(params)
    result = OrderResult.from_response(response)
    logger.info(
        "LIMIT order result: orderId=%s status=%s executedQty=%s price=%s",
        result.order_id, result.status, result.executed_qty, result.price,
    )
    return result


def place_stop_market_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: float,
    stop_price: float,
) -> OrderResult:
    """
    Place a STOP_MARKET order on Binance Futures (bonus order type).

    The order triggers a market execution when the mark price reaches
    stop_price. Commonly used for stop-loss protection.

    Parameters
    ----------
    client      : authenticated BinanceClient instance
    symbol      : e.g. 'BTCUSDT'
    side        : 'BUY' or 'SELL'
    quantity    : order size in base asset units
    stop_price  : trigger price
    """
    params: dict[str, Any] = {
        "symbol": symbol,
        "side": side,
        "type": "STOP_MARKET",
        "quantity": _format_quantity(quantity),
        "stopPrice": _format_price(stop_price),
    }
    logger.info(
        "Placing STOP_MARKET order: symbol=%s side=%s quantity=%s stopPrice=%s",
        symbol, side, quantity, stop_price,
    )
    response = client.new_order(params)
    result = OrderResult.from_response(response)
    logger.info(
        "STOP_MARKET order result: orderId=%s status=%s stopPrice=%s",
        result.order_id, result.status, result.stop_price,
    )
    return result


# Formatting helpers


def _format_quantity(qty: float) -> str:
    """
    Format quantity to avoid scientific notation (e.g. 1e-5 → '0.00001').
    Binance rejects scientific notation in request params.
    """
    return f"{qty:.8f}".rstrip("0").rstrip(".")


def _format_price(price: float) -> str:
    """Format price with up to 8 decimal places, stripping trailing zeros."""
    return f"{price:.8f}".rstrip("0").rstrip(".")
