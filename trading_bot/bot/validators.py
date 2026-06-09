"""
Input validation for trading bot CLI arguments.
All functions raise ValueError with a human-readable message on bad input.
No network calls are made here.
"""

from __future__ import annotations

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}


def validate_symbol(symbol: str) -> str:
    """Normalise and validate a trading symbol (e.g. 'btcusdt' → 'BTCUSDT')."""
    if not symbol or not isinstance(symbol, str):
        raise ValueError("Symbol must be a non-empty string.")
    symbol = symbol.strip().upper()
    if len(symbol) < 5:
        raise ValueError(f"Symbol '{symbol}' looks too short. Expected something like 'BTCUSDT'.")
    if not symbol.isalnum():
        raise ValueError(f"Symbol '{symbol}' contains invalid characters. Use only letters and digits.")
    return symbol


def validate_side(side: str) -> str:
    """Normalise and validate order side ('buy'/'sell' → 'BUY'/'SELL')."""
    if not side or not isinstance(side, str):
        raise ValueError("Side must be a non-empty string.")
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(f"Side must be one of {sorted(VALID_SIDES)}, got '{side}'.")
    return side


def validate_order_type(order_type: str) -> str:
    """Normalise and validate order type."""
    if not order_type or not isinstance(order_type, str):
        raise ValueError("Order type must be a non-empty string.")
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Order type must be one of {sorted(VALID_ORDER_TYPES)}, got '{order_type}'."
        )
    return order_type


def validate_quantity(quantity: str | float) -> float:
    """Validate and parse quantity — must be a positive finite number."""
    try:
        qty = float(quantity)
    except (TypeError, ValueError):
        raise ValueError(f"Quantity must be a numeric value, got '{quantity}'.")
    if qty <= 0:
        raise ValueError(f"Quantity must be greater than zero, got {qty}.")
    if not _is_finite(qty):
        raise ValueError("Quantity must be a finite number.")
    return qty


def validate_price(price: str | float) -> float:
    """Validate and parse price — must be a positive finite number."""
    try:
        p = float(price)
    except (TypeError, ValueError):
        raise ValueError(f"Price must be a numeric value, got '{price}'.")
    if p <= 0:
        raise ValueError(f"Price must be greater than zero, got {p}.")
    if not _is_finite(p):
        raise ValueError("Price must be a finite number.")
    return p


def validate_stop_price(stop_price: str | float) -> float:
    """Validate and parse stop price — must be a positive finite number."""
    try:
        sp = float(stop_price)
    except (TypeError, ValueError):
        raise ValueError(f"Stop price must be a numeric value, got '{stop_price}'.")
    if sp <= 0:
        raise ValueError(f"Stop price must be greater than zero, got {sp}.")
    if not _is_finite(sp):
        raise ValueError("Stop price must be a finite number.")
    return sp


def validate_order_args(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float,
    price: str | float | None = None,
    stop_price: str | float | None = None,
) -> dict:
    """
    Run all relevant validations for a complete order request.
    Returns a dict of cleaned/normalised values ready to pass to orders.py.
    Raises ValueError with a clear message on the first failure.
    """
    cleaned_symbol = validate_symbol(symbol)
    cleaned_side = validate_side(side)
    cleaned_type = validate_order_type(order_type)
    cleaned_qty = validate_quantity(quantity)

    cleaned_price: float | None = None
    cleaned_stop_price: float | None = None

    if cleaned_type == "LIMIT":
        if price is None:
            raise ValueError("Price is required for LIMIT orders.")
        cleaned_price = validate_price(price)

    if cleaned_type == "MARKET" and price is not None:
        raise ValueError("Price must not be provided for MARKET orders.")

    if cleaned_type == "STOP_MARKET":
        if stop_price is None:
            raise ValueError("--stop-price is required for STOP_MARKET orders.")
        cleaned_stop_price = validate_stop_price(stop_price)

    return {
        "symbol": cleaned_symbol,
        "side": cleaned_side,
        "order_type": cleaned_type,
        "quantity": cleaned_qty,
        "price": cleaned_price,
        "stop_price": cleaned_stop_price,
    }


# Helpers


def _is_finite(value: float) -> bool:
    import math
    return math.isfinite(value)
