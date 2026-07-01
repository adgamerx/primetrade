"""
Binance Futures Testnet REST client.

Wraps all HTTP communication with the Binance Futures Testnet API,
including request signing, error parsing, and structured logging.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Load .env file if present (no-op if python-dotenv not installed or file absent)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from .logging_config import get_logger

logger = get_logger("client")

TESTNET_BASE_URL = "https://testnet.binancefuture.com"
DEFAULT_TIMEOUT = 10  # seconds
MAX_RETRIES = 3


class BinanceAPIError(Exception):
    """Raised when the Binance API returns an error response."""

    def __init__(self, code: int, message: str, status_code: int = 0):
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(f"Binance API error {code}: {message}")


class BinanceClient:
    """
    Lightweight Binance Futures Testnet REST client.

    Handles:
    - HMAC-SHA256 request signing
    - Automatic retry on transient network errors
    - Structured logging of every request and response
    - Typed exception handling
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        base_url: str = TESTNET_BASE_URL,
        timeout: int = DEFAULT_TIMEOUT,
    ):
        self.api_key = api_key or os.environ.get("BINANCE_TESTNET_API_KEY", "")
        self.api_secret = api_secret or os.environ.get("BINANCE_TESTNET_API_SECRET", "")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

        if not self.api_key or not self.api_secret:
            raise ValueError(
                "API key and secret are required. "
                "Set BINANCE_TESTNET_API_KEY and BINANCE_TESTNET_API_SECRET environment variables "
                "or pass them directly."
            )

        self._session = self._build_session()
        logger.info("BinanceClient initialised (base_url=%s)", self.base_url)

    # ── Session setup ──────────────────────────────────────────────────────────

    @staticmethod
    def _build_session() -> requests.Session:
        """Build a requests Session with retry logic."""
        session = requests.Session()
        retry = Retry(
            total=MAX_RETRIES,
            backoff_factor=0.5,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST", "DELETE"],
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    # ── Signing ────────────────────────────────────────────────────────────────

    def _sign(self, params: Dict[str, Any]) -> str:
        """Return the HMAC-SHA256 signature for the given params dict."""
        query_string = urlencode(params)
        return hmac.new(
            self.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()  # type: ignore[attr-defined]

    def _add_signature(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Inject timestamp + signature into a params dict (mutates and returns it)."""
        params["timestamp"] = int(time.time() * 1000)
        params["signature"] = self._sign(params)
        return params

    # ── HTTP helpers ───────────────────────────────────────────────────────────

    def _headers(self) -> Dict[str, str]:
        return {"X-MBX-APIKEY": self.api_key}

    def _handle_response(self, response: requests.Response) -> Dict[str, Any]:
        """Parse and validate the API response, raising BinanceAPIError on failure."""
        logger.debug(
            "Response | status=%s url=%s body=%s",
            response.status_code,
            response.url,
            response.text[:500],  # truncate very long bodies in logs
        )
        try:
            data = response.json()
        except ValueError:
            response.raise_for_status()
            return {}

        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            # Binance error responses have a negative code field
            if int(data["code"]) < 0:
                raise BinanceAPIError(
                    code=data["code"],
                    message=data.get("msg", "Unknown error"),
                    status_code=response.status_code,
                )

        if not response.ok:
            raise BinanceAPIError(
                code=response.status_code,
                message=response.text,
                status_code=response.status_code,
            )

        return data

    def get(self, endpoint: str, params: Optional[Dict[str, Any]] = None, signed: bool = False) -> Any:
        """Perform a signed or unsigned GET request."""
        params = params or {}
        if signed:
            params = self._add_signature(params)

        url = f"{self.base_url}{endpoint}"
        logger.debug("GET %s | params=%s", url, {k: v for k, v in params.items() if k != "signature"})

        try:
            response = self._session.get(
                url, params=params, headers=self._headers(), timeout=self.timeout
            )
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network error on GET %s: %s", url, exc)
            raise
        except requests.exceptions.Timeout:
            logger.error("Timeout on GET %s", url)
            raise

        return self._handle_response(response)

    def post(self, endpoint: str, params: Optional[Dict[str, Any]] = None, signed: bool = True) -> Any:
        """Perform a signed POST request (default for order placement)."""
        params = params or {}
        if signed:
            params = self._add_signature(params)

        url = f"{self.base_url}{endpoint}"
        logger.debug("POST %s | params=%s", url, {k: v for k, v in params.items() if k != "signature"})

        try:
            response = self._session.post(
                url, params=params, headers=self._headers(), timeout=self.timeout
            )
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network error on POST %s: %s", url, exc)
            raise
        except requests.exceptions.Timeout:
            logger.error("Timeout on POST %s", url)
            raise

        return self._handle_response(response)

    # ── Public convenience methods ─────────────────────────────────────────────

    def get_server_time(self) -> int:
        """Return Binance server time in milliseconds."""
        data = self.get("/fapi/v1/time")
        return data["serverTime"]

    def get_exchange_info(self) -> Dict[str, Any]:
        """Return exchange info (symbols, filters, etc.)."""
        return self.get("/fapi/v1/exchangeInfo")

    def get_account(self) -> Dict[str, Any]:
        """Return account information (requires API key + secret)."""
        return self.get("/fapi/v2/account", signed=True)
