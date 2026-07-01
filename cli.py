#!/usr/bin/env python3
"""
cli.py

CLI entry point for the Binance Futures Testnet trading bot.

Usage examples:
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
    python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 60000
    python cli.py --symbol BTCUSDT --side BUY --type STOP_LIMIT --quantity 0.01 --price 61000 --stop-price 60900
    python cli.py --ping   # connectivity/auth sanity check
"""

import argparse
import sys

from dotenv import load_dotenv

load_dotenv()  # loads BINANCE_API_KEY / BINANCE_API_SECRET from a .env file if present

from bot.logging_config import get_logger
from bot.orders import place_order
from bot.validators import ValidationError, validate_order_args
from bot.client import BinanceClientError, BinanceFuturesTestnetClient

logger = get_logger()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Place MARKET / LIMIT / STOP_LIMIT orders on Binance Futures Testnet (USDT-M).",
    )
    parser.add_argument(
        "--ping",
        action="store_true",
        help="Check connectivity and API credentials, then exit.",
    )
    parser.add_argument("--symbol", type=str, help="Trading pair, e.g. BTCUSDT")
    parser.add_argument("--side", type=str, help="BUY or SELL")
    parser.add_argument(
        "--type",
        dest="order_type",
        type=str,
        help="MARKET, LIMIT, or STOP_LIMIT (bonus)",
    )
    parser.add_argument("--quantity", type=str, help="Order quantity, e.g. 0.01")
    parser.add_argument(
        "--price",
        type=str,
        default=None,
        help="Limit price. Required for LIMIT and STOP_LIMIT orders.",
    )
    parser.add_argument(
        "--stop-price",
        dest="stop_price",
        type=str,
        default=None,
        help="Trigger price. Required for STOP_LIMIT orders only.",
    )
    return parser


def print_summary(order: dict) -> None:
    print("\n--- Order Request Summary ---")
    print(f"  Symbol      : {order['symbol']}")
    print(f"  Side        : {order['side']}")
    print(f"  Type        : {order['order_type']}")
    print(f"  Quantity    : {order['quantity']}")
    if order["price"] is not None:
        print(f"  Price       : {order['price']}")
    if order["stop_price"] is not None:
        print(f"  Stop Price  : {order['stop_price']}")
    print("------------------------------\n")


def print_result(result: dict) -> None:
    if result["success"]:
        print("--- Order Response ---")
        print(f"  Order ID      : {result['orderId']}")
        print(f"  Status        : {result['status']}")
        print(f"  Symbol        : {result['symbol']}")
        print(f"  Side          : {result['side']}")
        print(f"  Type          : {result['type']}")
        print(f"  Orig Qty      : {result['origQty']}")
        print(f"  Executed Qty  : {result['executedQty']}")
        if result.get("price"):
            print(f"  Price         : {result['price']}")
        if result.get("avgPrice") is not None:
            print(f"  Avg Price     : {result['avgPrice']}")
        print("-----------------------")
        print("\n✅ SUCCESS: Order placed successfully.\n")
    else:
        print("--- Order Failed ---")
        print(f"  Request : {result['request']}")
        print(f"  Error   : {result['error']}")
        print("---------------------")
        print("\n❌ FAILURE: Order was not placed.\n")


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.ping:
        try:
            client = BinanceFuturesTestnetClient()
            client.ping()
            print("✅ Connection OK — credentials and testnet endpoint are working.")
            return 0
        except BinanceClientError as exc:
            print(f"❌ Connection failed: {exc}")
            return 1

    if not all([args.symbol, args.side, args.order_type, args.quantity]):
        parser.error(
            "--symbol, --side, --type, and --quantity are required "
            "(or use --ping to test your connection)."
        )

    try:
        order = validate_order_args(
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
        )
    except ValidationError as exc:
        logger.error("Validation failed: %s", exc)
        print(f"❌ Invalid input: {exc}")
        return 1

    print_summary(order)

    try:
        client = BinanceFuturesTestnetClient()
    except BinanceClientError as exc:
        logger.error("Client init failed: %s", exc)
        print(f"❌ Could not connect: {exc}")
        return 1

    result = place_order(order, client=client)
    print_result(result)

    return 0 if result["success"] else 1


if __name__ == "__main__":
    sys.exit(main())
