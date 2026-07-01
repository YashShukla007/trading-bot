"""
orders.py

Order placement logic: translates a clean, validated order request into
the exact parameters Binance Futures expects, calls the client layer, and
normalizes the response for the CLI to print.
"""

from bot.client import BinanceClientError, BinanceFuturesTestnetClient
from bot.logging_config import get_logger

logger = get_logger()


class OrderError(Exception):
    """Raised when an order cannot be built or placed."""


def _build_order_params(order: dict) -> dict:
    """
    Converts a validated order dict (see validators.validate_order_args)
    into Binance Futures API kwargs.
    """
    symbol = order["symbol"]
    side = order["side"]
    order_type = order["order_type"]
    quantity = order["quantity"]
    price = order["price"]
    stop_price = order["stop_price"]

    params = {
        "symbol": symbol,
        "side": side,
        "quantity": quantity,
    }

    if order_type == "MARKET":
        params["type"] = "MARKET"

    elif order_type == "LIMIT":
        params["type"] = "LIMIT"
        params["price"] = price
        params["timeInForce"] = "GTC"  # Good-Til-Cancelled: standard default for limit orders

    elif order_type == "STOP_LIMIT":
        # Bonus order type. Binance Futures represents this as STOP order
        # type carrying both a trigger stopPrice and a limit price.
        params["type"] = "STOP"
        params["price"] = price
        params["stopPrice"] = stop_price
        params["timeInForce"] = "GTC"

    else:
        raise OrderError(f"Unsupported order type: {order_type}")

    return params


def place_order(order: dict, client: BinanceFuturesTestnetClient = None) -> dict:
    """
    Places an order given a validated order dict. Returns a normalized
    result dict for display, on both success and (handled) failure.

    order dict shape (see validators.validate_order_args):
        {symbol, side, order_type, quantity, price, stop_price}
    """
    client = client or BinanceFuturesTestnetClient()
    params = _build_order_params(order)

    logger.info(
        "Placing %s %s order: %s %s @ %s",
        order["side"],
        order["order_type"],
        order["quantity"],
        order["symbol"],
        order["price"] if order["price"] else "MARKET",
    )

    try:
        response = client.place_order(**params)
    except BinanceClientError as exc:
        logger.error("Order failed: %s", exc)
        return {
            "success": False,
            "request": params,
            "error": str(exc),
        }

    is_algo_response = "algoId" in response

    if is_algo_response:
        result = {
            "success": True,
            "request": params,
            "orderId": response.get("algoId"),
            "status": response.get("algoStatus"),
            "symbol": response.get("symbol"),
            "side": response.get("side"),
            "type": response.get("orderType"),
            "executedQty": "0.0000",
            "avgPrice": None,
            "origQty": response.get("quantity"),
            "price": response.get("price"),
            "raw": response,
        }
    else:
        result = {
            "success": True,
            "request": params,
            "orderId": response.get("orderId"),
            "status": response.get("status"),
            "symbol": response.get("symbol"),
            "side": response.get("side"),
            "type": response.get("type"),
            "executedQty": response.get("executedQty"),
            "avgPrice": response.get("avgPrice"),
            "origQty": response.get("origQty"),
            "price": response.get("price"),
            "raw": response,
        }
    logger.info(
        "Order placed successfully: orderId=%s status=%s executedQty=%s",
        result["orderId"],
        result["status"],
        result["executedQty"],
    )
    return result
