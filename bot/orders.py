"""
Order placement logic for Binance Futures Testnet.

This module provides the OrderManager class which wraps all order-related
API endpoints, formats responses for display, and logs every interaction.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Optional

from .client import BinanceClient, BinanceAPIError
from .logging_config import get_logger
from .validators import validate_order_params, ValidationError

logger = get_logger("orders")

ORDER_ENDPOINT = "/fapi/v1/order"


class OrderResult:
    """Structured representation of a placed order response."""

    def __init__(self, raw: Dict[str, Any]):
        self.raw = raw
        self.order_id: int = raw.get("orderId", 0)
        self.symbol: str = raw.get("symbol", "")
        self.status: str = raw.get("status", "")
        self.side: str = raw.get("side", "")
        self.order_type: str = raw.get("type", "")
        self.orig_qty: str = raw.get("origQty", "0")
        self.executed_qty: str = raw.get("executedQty", "0")
        self.avg_price: str = raw.get("avgPrice", "0")
        self.price: str = raw.get("price", "0")
        self.stop_price: str = raw.get("stopPrice", "0")
        self.time_in_force: str = raw.get("timeInForce", "")
        self.client_order_id: str = raw.get("clientOrderId", "")
        self.update_time: int = raw.get("updateTime", 0)

    def summary(self) -> str:
        """Return a human-readable summary string."""
        lines = [
            "─" * 50,
            "  ORDER PLACED SUCCESSFULLY",
            "─" * 50,
            f"  Order ID       : {self.order_id}",
            f"  Client Order ID: {self.client_order_id}",
            f"  Symbol         : {self.symbol}",
            f"  Side           : {self.side}",
            f"  Type           : {self.order_type}",
            f"  Status         : {self.status}",
            f"  Original Qty   : {self.orig_qty}",
            f"  Executed Qty   : {self.executed_qty}",
        ]
        if self.avg_price and self.avg_price not in ("0", "0.00000000"):
            lines.append(f"  Avg Fill Price : {self.avg_price}")
        if self.price and self.price not in ("0", "0.00000000"):
            lines.append(f"  Limit Price    : {self.price}")
        if self.stop_price and self.stop_price not in ("0", "0.00000000"):
            lines.append(f"  Stop Price     : {self.stop_price}")
        if self.time_in_force:
            lines.append(f"  Time in Force  : {self.time_in_force}")
        lines.append("─" * 50)
        return "\n".join(lines)


class OrderManager:
    """
    Handles order creation for Binance Futures Testnet.

    Supports:
    - MARKET orders
    - LIMIT orders
    - STOP_MARKET orders (bonus order type)
    """

    def __init__(self, client: BinanceClient):
        self.client = client

    # ── Internal helpers ───────────────────────────────────────────────────────

    def _build_params(self, validated: Dict[str, Any]) -> Dict[str, Any]:
        """Convert validated order dict into Binance API params."""
        params: Dict[str, Any] = {
            "symbol": validated["symbol"],
            "side": validated["side"],
            "type": validated["order_type"],
            "quantity": str(validated["quantity"]),
        }

        order_type = validated["order_type"]

        if order_type == "LIMIT":
            params["price"] = str(validated["price"])
            params["timeInForce"] = "GTC"  # Good Till Cancelled

        elif order_type == "STOP_MARKET":
            params["stopPrice"] = str(validated["stop_price"])

        return params

    def _log_request(self, params: Dict[str, Any]) -> None:
        """Log the outgoing order request (without sensitive fields)."""
        safe = {k: v for k, v in params.items() if k not in ("timestamp", "signature")}
        logger.info("Placing order | %s", safe)

    def _log_response(self, result: OrderResult) -> None:
        """Log the order response details."""
        logger.info(
            "Order response | orderId=%s symbol=%s status=%s executedQty=%s avgPrice=%s",
            result.order_id,
            result.symbol,
            result.status,
            result.executed_qty,
            result.avg_price,
        )

    # ── Public API ─────────────────────────────────────────────────────────────

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str | float | Decimal,
        price: Optional[str | float | Decimal] = None,
        stop_price: Optional[str | float | Decimal] = None,
    ) -> OrderResult:
        """
        Validate inputs, build params, call the API, and return an OrderResult.

        Args:
            symbol:      Trading pair, e.g. 'BTCUSDT'.
            side:        'BUY' or 'SELL'.
            order_type:  'MARKET', 'LIMIT', or 'STOP_MARKET'.
            quantity:    Order quantity.
            price:       Required for LIMIT orders.
            stop_price:  Required for STOP_MARKET orders.

        Returns:
            OrderResult with parsed response fields.

        Raises:
            ValidationError:  Invalid input parameters.
            BinanceAPIError:  API-level error.
            requests.exceptions.*: Network-level error.
        """
        # 1. Validate
        try:
            validated = validate_order_params(
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=price,
                stop_price=stop_price,
            )
        except ValidationError as exc:
            logger.error("Validation failed: %s", exc)
            raise

        # 2. Build params and log request
        params = self._build_params(validated)
        self._log_request(params)

        # 3. Call API
        try:
            raw_response = self.client.post(ORDER_ENDPOINT, params=params)
        except BinanceAPIError as exc:
            logger.error(
                "API error placing %s %s %s: code=%s msg=%s",
                validated["order_type"],
                validated["side"],
                validated["symbol"],
                exc.code,
                exc.message,
            )
            raise
        except Exception as exc:
            logger.error("Unexpected error placing order: %s", exc)
            raise

        # 4. Parse and log response
        result = OrderResult(raw_response)
        self._log_response(result)

        return result

    def place_market_order(
        self, symbol: str, side: str, quantity: str | float | Decimal
    ) -> OrderResult:
        """Convenience method for MARKET orders."""
        return self.place_order(symbol=symbol, side=side, order_type="MARKET", quantity=quantity)

    def place_limit_order(
        self, symbol: str, side: str, quantity: str | float | Decimal, price: str | float | Decimal
    ) -> OrderResult:
        """Convenience method for LIMIT orders."""
        return self.place_order(
            symbol=symbol, side=side, order_type="LIMIT", quantity=quantity, price=price
        )

    def place_stop_market_order(
        self, symbol: str, side: str, quantity: str | float | Decimal, stop_price: str | float | Decimal
    ) -> OrderResult:
        """Convenience method for STOP_MARKET orders."""
        return self.place_order(
            symbol=symbol,
            side=side,
            order_type="STOP_MARKET",
            quantity=quantity,
            stop_price=stop_price,
        )
