"""
Binance Futures Testnet REST client.

Responsibilities:
  - HMAC-SHA256 request signing
  - HTTP communication via requests.Session
  - Structured logging of every request and response
  - Mapping HTTP / Binance API errors to typed exceptions

This module has NO knowledge of CLI args or order business logic.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
from typing import Any
from urllib.parse import urlencode

import requests

logger = logging.getLogger(__name__)

TESTNET_BASE_URL = "https://testnet.binancefuture.com"
DEFAULT_TIMEOUT = 10  # seconds


class BinanceAPIError(Exception):
    """Raised when Binance returns a non-2xx response or an error payload."""

    def __init__(self, code: int, message: str, status_code: int | None = None):
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(f"Binance API error {code}: {message}")


class BinanceNetworkError(Exception):
    """Raised on connection failures, timeouts, or other transport errors."""


class BinanceClient:
    """
    Thin wrapper around the Binance Futures Testnet REST API.

    Parameters
    ----------
    api_key : str
        Your testnet API key (X-MBX-APIKEY header).
    api_secret : str
        Your testnet API secret (used for HMAC-SHA256 signing).
    base_url : str
        Override for non-default environments.
    timeout : int
        Per-request timeout in seconds.
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = TESTNET_BASE_URL,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must both be non-empty strings.")
        self._api_key = api_key
        self._api_secret = api_secret
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        logger.debug("BinanceClient initialised (base_url=%s)", self._base_url)

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    def new_order(self, params: dict[str, Any]) -> dict[str, Any]:
        """Place a new order. Returns the full Binance response dict."""
        return self._signed_post("/fapi/v1/order", params)

    def get_account(self) -> dict[str, Any]:
        """Fetch account information (useful for sanity checks)."""
        return self._signed_get("/fapi/v2/account", {})

    # ------------------------------------------------------------------
    # Internal request methods
    # ------------------------------------------------------------------

    def _signed_post(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        params = self._attach_timestamp(params)
        params["signature"] = self._sign(params)
        url = f"{self._base_url}{path}"

        logger.debug("→ REQUEST  POST %s params=%s", path, self._safe_params(params))
        try:
            response = self._session.post(url, data=params, timeout=self._timeout)
        except requests.ConnectionError as exc:
            logger.error("✗ NETWORK_ERROR  POST %s  %s", path, exc)
            raise BinanceNetworkError(f"Connection failed: {exc}") from exc
        except requests.Timeout as exc:
            logger.error("✗ NETWORK_ERROR  POST %s  request timed out", path)
            raise BinanceNetworkError("Request timed out.") from exc

        return self._handle_response(response, "POST", path)

    def _signed_get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        params = self._attach_timestamp(params)
        params["signature"] = self._sign(params)
        url = f"{self._base_url}{path}"

        logger.debug("→ REQUEST  GET %s params=%s", path, self._safe_params(params))
        try:
            response = self._session.get(url, params=params, timeout=self._timeout)
        except requests.ConnectionError as exc:
            logger.error("✗ NETWORK_ERROR  GET %s  %s", path, exc)
            raise BinanceNetworkError(f"Connection failed: {exc}") from exc
        except requests.Timeout as exc:
            logger.error("✗ NETWORK_ERROR  GET %s  request timed out", path)
            raise BinanceNetworkError("Request timed out.") from exc

        return self._handle_response(response, "GET", path)

    def _handle_response(
        self, response: requests.Response, method: str, path: str
    ) -> dict[str, Any]:
        """Parse and log the response; raise on errors."""
        status = response.status_code
        try:
            body = response.json()
        except ValueError:
            body = {"raw": response.text}

        if status >= 400:
            code = body.get("code", status)
            msg = body.get("msg", response.text)
            logger.error(
                "✗ API_ERROR  %s %s  status=%d  code=%s  msg=%s",
                method, path, status, code, msg,
            )
            raise BinanceAPIError(code=code, message=msg, status_code=status)

        logger.debug("← RESPONSE %s %s  status=%d  body=%s", method, path, status, body)
        return body

    # ------------------------------------------------------------------
    # Signing utilities
    # ------------------------------------------------------------------

    @staticmethod
    def _attach_timestamp(params: dict[str, Any]) -> dict[str, Any]:
        params = dict(params)
        params["timestamp"] = int(time.time() * 1000)
        return params

    def _sign(self, params: dict[str, Any]) -> str:
        query_string = urlencode(params)
        return hmac.new(
            self._api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    @staticmethod
    def _safe_params(params: dict[str, Any]) -> dict[str, Any]:
        """Return a copy of params with the signature redacted for log safety."""
        safe = dict(params)
        if "signature" in safe:
            safe["signature"] = "***"
        return safe
