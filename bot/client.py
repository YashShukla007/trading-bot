"""
client.py

Thin wrapper around python-binance's Client, scoped to Binance Futures
Testnet (USDT-M). This is the ONLY module that talks to the network.
Keeping the API layer separate from orders.py / cli.py means:
- credentials & connection setup live in exactly one place
- every raw request/response is logged here, consistently
- the rest of the app never touches python-binance directly
"""

import os

from binance.client import Client
from binance.exceptions import BinanceAPIException, BinanceOrderException, BinanceRequestException

from bot.logging_config import get_logger

logger = get_logger()

FUTURES_TESTNET_BASE_URL = "https://demo-fapi.binance.com"


class BinanceClientError(Exception):
    """Raised for any client-layer failure (auth, network, or API error)."""


class BinanceFuturesTestnetClient:
    """
    Wraps python-binance's Client configured for Futures Testnet (USDT-M).

    Credentials are read from environment variables so secrets never end
    up in source code or shell history:
        BINANCE_API_KEY
        BINANCE_API_SECRET
    """

    def __init__(self, api_key: str = None, api_secret: str = None):
        self.api_key = api_key or os.getenv("BINANCE_API_KEY")
        self.api_secret = api_secret or os.getenv("BINANCE_API_SECRET")

        if not self.api_key or not self.api_secret:
            raise BinanceClientError(
                "Missing API credentials. Set BINANCE_API_KEY and BINANCE_API_SECRET "
                "as environment variables (see README / .env.example)."
            )

        try:
            # Binance retired the old standalone testnet.binancefuture.com
            # portal in favor of "Demo Trading", which uses a regular
            # Binance account and a separate REST base URL. We create a
            # plain Client and explicitly point FUTURES_URL at the current
            # Futures Demo Trading endpoint rather than relying on
            # python-binance's built-in testnet=True flag, which still
            # targets the decommissioned domain.
            self.client = Client(self.api_key, self.api_secret)
            self.client.FUTURES_URL = FUTURES_TESTNET_BASE_URL + "/fapi"
            logger.debug("Initialized Binance client against %s", FUTURES_TESTNET_BASE_URL)
        except Exception as exc:
            logger.error("Failed to initialize Binance client: %s", exc)
            raise BinanceClientError(f"Failed to initialize Binance client: {exc}") from exc

    def ping(self):
        """Basic connectivity/auth check. Useful for a 'is my setup working' sanity test."""
        logger.debug("Pinging Futures Testnet and fetching server time")
        try:
            server_time = self.client.futures_time()
            logger.info("Connected. Server time: %s", server_time.get("serverTime"))
            return server_time
        except (BinanceAPIException, BinanceRequestException) as exc:
            logger.error("Ping failed: %s", exc)
            raise BinanceClientError(f"Could not reach Binance Futures Testnet: {exc}") from exc

    def place_order(self, **params):
        """
        Places a futures order. `params` is the exact kwarg set expected by
        python-binance's futures_create_order (symbol, side, type, quantity,
        price, timeInForce, stopPrice, etc.) -- orders.py is responsible for
        assembling this dict correctly per order type.
        """
        logger.debug("Submitting order request: %s", params)
        try:
            response = self.client.futures_create_order(**params)
            logger.debug("Raw order response: %s", response)
            return response
        except BinanceOrderException as exc:
            logger.error("Order rejected by exchange: %s | request=%s", exc, params)
            raise BinanceClientError(f"Order rejected: {exc}") from exc
        except BinanceAPIException as exc:
            logger.error("Binance API error: %s | request=%s", exc, params)
            raise BinanceClientError(f"Binance API error: {exc}") from exc
        except BinanceRequestException as exc:
            logger.error("Network/request error: %s | request=%s", exc, params)
            raise BinanceClientError(f"Network error while placing order: {exc}") from exc
        except Exception as exc:
            logger.error("Unexpected error placing order: %s | request=%s", exc, params)
            raise BinanceClientError(f"Unexpected error placing order: {exc}") from exc
