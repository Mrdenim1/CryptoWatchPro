"""
Configuration file for P2P market monitoring
"""

import os

# Monitoring settings
MONITORING_INTERVAL = 20  # seconds
MAX_HISTORICAL_RECORDS = 1000
ALERT_CHECK_INTERVAL = 30  # seconds

# Alert thresholds
DEFAULT_MIN_SPREAD_ALERT = 2.0  # percentage
DEFAULT_MIN_PROFIT_ALERT = 10.0  # in fiat currency

# P2P platforms configuration
P2P_PLATFORMS = {
    'binance': {
        'name': 'Binance P2P',
        'base_url': 'https://p2p.binance.com/en/trade',
        'api_url': 'https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search',
        'enabled': True,
        'rate_limit': 1.0,  # seconds between requests
        'max_rows': 20
    },
    'okx': {
        'name': 'OKX P2P',
        'base_url': 'https://www.okx.com/p2p',
        'api_url': 'https://www.okx.com/v3/c2c/tradingOrders/books',
        'enabled': True,  # Will try to implement
        'rate_limit': 1.5,
        'max_rows': 20
    },
    'kucoin': {
        'name': 'KuCoin P2P',
        'base_url': 'https://www.kucoin.com/p2p',
        'api_url': 'https://www.kucoin.com/api/otc/item/getAdvList',
        'enabled': True,  # Will try to implement
        'rate_limit': 1.0,
        'max_rows': 20
    },
    'bybit': {
        'name': 'Bybit P2P',
        'base_url': 'https://www.bybit.com/fiat',
        'api_url': 'https://api2.bybit.com/fiat/otc/item/online',
        'enabled': True,  # Will try to implement
        'rate_limit': 1.0,
        'max_rows': 20
    }
}

# Currencies to monitor
CRYPTO_CURRENCIES = ['USDT', 'USDC', 'BTC', 'ETH']
FIAT_CURRENCY = 'PEN'

# Scraping settings
REQUEST_TIMEOUT = 15
MAX_RETRIES = 3
RATE_LIMIT_DELAY = 1.0  # Base delay between requests

# User agents for rotation
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) Gecko/20100101 Firefox/121.0'
]

# Data export settings
EXPORT_FORMATS = ['CSV', 'JSON', 'Excel']
MAX_EXPORT_RECORDS = 10000

# Database/Storage settings (for historical data)
HISTORICAL_DATA_FILE = 'historical_data.json'
ALERTS_LOG_FILE = 'alerts_log.json'
