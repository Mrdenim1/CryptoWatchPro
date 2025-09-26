"""
Enhanced web scraper for P2P market data with multiple platform support
"""

import requests
import json
import random
import time
from typing import List, Dict, Optional, Tuple
from datetime import datetime
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging

from config import P2P_PLATFORMS, CRYPTO_CURRENCIES, FIAT_CURRENCY, REQUEST_TIMEOUT, MAX_RETRIES, USER_AGENTS, RATE_LIMIT_DELAY
from utils import safe_rate_limit, validate_price_data, clean_merchant_name, filter_valid_offers

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class P2PScraper:
    def __init__(self):
        self.session = requests.Session()
        self.last_request_times = {}  # Track last request time per platform
        
    def get_random_headers(self) -> Dict[str, str]:
        """Generate random headers to avoid detection"""
        return {
            'User-Agent': random.choice(USER_AGENTS),
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'en-US,en;q=0.9,es;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Cache-Control': 'no-cache',
            'Pragma': 'no-cache',
            'Sec-Fetch-Dest': 'empty',
            'Sec-Fetch-Mode': 'cors',
            'Sec-Fetch-Site': 'same-origin'
        }

    def scrape_binance_p2p(self, crypto: str, trade_type: str = 'BUY') -> List[Dict]:
        """
        Scrape Binance P2P data with improved error handling
        trade_type: 'BUY' or 'SELL'
        """
        offers = []
        platform_key = 'binance'
        
        try:
            # Apply rate limiting
            if platform_key in self.last_request_times:
                safe_rate_limit(P2P_PLATFORMS[platform_key], self.last_request_times[platform_key])
            
            url = P2P_PLATFORMS[platform_key]['api_url']
            
            payload = {
                "proMerchant": None,
                "page": 1,
                "rows": P2P_PLATFORMS[platform_key]['max_rows'],
                "payTypes": [],
                "countries": [],
                "publisherType": None,
                "tradeType": trade_type,
                "asset": crypto,
                "fiat": FIAT_CURRENCY,
                "merchantCheck": True
            }

            headers = self.get_random_headers()
            headers.update({
                'Content-Type': 'application/json',
                'Origin': 'https://p2p.binance.com',
                'Referer': f'https://p2p.binance.com/en/trade/all-payments/{crypto}'
            })

            for attempt in range(MAX_RETRIES):
                try:
                    self.last_request_times[platform_key] = time.time()
                    response = self.session.post(url, json=payload, headers=headers, timeout=REQUEST_TIMEOUT)
                    response.raise_for_status()

                    data = response.json()

                    if data.get('success') and data.get('data'):
                        for item in data['data']:
                            adv = item.get('adv', {})
                            advertiser = item.get('advertiser', {})

                            # Validate and clean data
                            price = validate_price_data(adv.get('price', 0))
                            available = validate_price_data(adv.get('surplusAmount', 0))
                            
                            if price > 0 and available > 0:  # Only add valid offers
                                offer = {
                                    'platform': 'Binance P2P',
                                    'crypto': crypto,
                                    'fiat': FIAT_CURRENCY,
                                    'trade_type': trade_type,
                                    'price': price,
                                    'available_amount': available,
                                    'min_limit': validate_price_data(adv.get('minSingleTransAmount', 0)),
                                    'max_limit': validate_price_data(adv.get('maxSingleTransAmount', 0)),
                                    'payment_methods': [method.get('identifier', '') for method in adv.get('tradeMethods', [])],
                                    'merchant_name': clean_merchant_name(advertiser.get('nickName', '')),
                                    'completion_rate': float(advertiser.get('monthFinishRate', 0)) * 100,
                                    'orders_completed': advertiser.get('monthOrderCount', 0),
                                    'link': f"https://p2p.binance.com/en/advertiserDetail?advertiserNo={advertiser.get('userNo', '')}",
                                    'timestamp': datetime.now()
                                }
                                offers.append(offer)

                        logger.info(f"Successfully scraped {len(offers)} {trade_type} offers from Binance P2P for {crypto}")
                        break  # Success, exit retry loop

                except requests.exceptions.Timeout:
                    logger.warning(f"Timeout scraping Binance P2P {crypto} {trade_type}, attempt {attempt + 1}")
                except requests.exceptions.RequestException as e:
                    logger.warning(f"Request error scraping Binance P2P {crypto} {trade_type}, attempt {attempt + 1}: {e}")
                    
                if attempt < MAX_RETRIES - 1:
                    time.sleep(2 ** attempt + random.uniform(0, 1))  # Exponential backoff with jitter

        except Exception as e:
            logger.error(f"Error scraping Binance P2P {crypto} {trade_type}: {e}")

        return offers

    def scrape_okx_p2p(self, crypto: str, trade_type: str = 'BUY') -> List[Dict]:
        """
        Attempt to scrape OKX P2P data
        Note: This is experimental and may need adjustment based on actual API
        """
        offers = []
        platform_key = 'okx'
        
        try:
            # Apply rate limiting
            if platform_key in self.last_request_times:
                safe_rate_limit(P2P_PLATFORMS[platform_key], self.last_request_times[platform_key])
            
            # OKX API endpoint (this might need adjustment)
            url = P2P_PLATFORMS[platform_key]['api_url']
            
            # Convert trade type to OKX format
            okx_side = 'buy' if trade_type == 'BUY' else 'sell'
            
            params = {
                'quoteCurrency': FIAT_CURRENCY,
                'baseCurrency': crypto,
                'side': okx_side,
                'paymentMethod': 'all',
                'userType': 'all',
                't': int(time.time() * 1000)
            }

            headers = self.get_random_headers()
            headers.update({
                'Origin': 'https://www.okx.com',
                'Referer': 'https://www.okx.com/p2p'
            })

            for attempt in range(MAX_RETRIES):
                try:
                    self.last_request_times[platform_key] = time.time()
                    response = self.session.get(url, params=params, headers=headers, timeout=REQUEST_TIMEOUT)
                    
                    if response.status_code == 200:
                        try:
                            data = response.json()
                            # Parse OKX response format (this will need adjustment based on actual response)
                            if 'data' in data and isinstance(data['data'], list):
                                for item in data['data']:
                                    price = validate_price_data(item.get('price', 0))
                                    available = validate_price_data(item.get('availableAmount', 0))
                                    
                                    if price > 0 and available > 0:
                                        offer = {
                                            'platform': 'OKX P2P',
                                            'crypto': crypto,
                                            'fiat': FIAT_CURRENCY,
                                            'trade_type': trade_type,
                                            'price': price,
                                            'available_amount': available,
                                            'min_limit': validate_price_data(item.get('minAmount', 0)),
                                            'max_limit': validate_price_data(item.get('maxAmount', 0)),
                                            'payment_methods': item.get('paymentMethods', []),
                                            'merchant_name': clean_merchant_name(item.get('nickName', '')),
                                            'completion_rate': float(item.get('completionRate', 0)),
                                            'orders_completed': item.get('orderCount', 0),
                                            'link': f"https://www.okx.com/p2p/ads/{item.get('id', '')}",
                                            'timestamp': datetime.now()
                                        }
                                        offers.append(offer)
                                
                                logger.info(f"Successfully scraped {len(offers)} {trade_type} offers from OKX P2P for {crypto}")
                                break
                        except json.JSONDecodeError:
                            logger.warning(f"Invalid JSON response from OKX P2P for {crypto} {trade_type}")
                    else:
                        logger.warning(f"HTTP {response.status_code} from OKX P2P for {crypto} {trade_type}")
                        
                except requests.exceptions.RequestException as e:
                    logger.warning(f"Request error scraping OKX P2P {crypto} {trade_type}, attempt {attempt + 1}: {e}")
                    
                if attempt < MAX_RETRIES - 1:
                    time.sleep(2 ** attempt + random.uniform(0, 1))

        except Exception as e:
            logger.error(f"Error scraping OKX P2P {crypto} {trade_type}: {e}")

        return offers

    def scrape_kucoin_p2p(self, crypto: str, trade_type: str = 'BUY') -> List[Dict]:
        """
        Attempt to scrape KuCoin P2P data
        Note: This is experimental and may need adjustment based on actual API
        """
        offers = []
        platform_key = 'kucoin'
        
        try:
            # Apply rate limiting
            if platform_key in self.last_request_times:
                safe_rate_limit(P2P_PLATFORMS[platform_key], self.last_request_times[platform_key])
            
            url = P2P_PLATFORMS[platform_key]['api_url']
            
            # KuCoin API parameters (this might need adjustment)
            params = {
                'currency': crypto,
                'legal': FIAT_CURRENCY,
                'side': trade_type.lower(),
                'pageSize': P2P_PLATFORMS[platform_key]['max_rows'],
                'page': 1
            }

            headers = self.get_random_headers()
            headers.update({
                'Origin': 'https://www.kucoin.com',
                'Referer': 'https://www.kucoin.com/p2p'
            })

            for attempt in range(MAX_RETRIES):
                try:
                    self.last_request_times[platform_key] = time.time()
                    response = self.session.get(url, params=params, headers=headers, timeout=REQUEST_TIMEOUT)
                    
                    if response.status_code == 200:
                        try:
                            data = response.json()
                            # Parse KuCoin response format (this will need adjustment based on actual response)
                            if data.get('success') and 'data' in data:
                                items = data['data'].get('items', [])
                                for item in items:
                                    price = validate_price_data(item.get('price', 0))
                                    available = validate_price_data(item.get('availableAmount', 0))
                                    
                                    if price > 0 and available > 0:
                                        offer = {
                                            'platform': 'KuCoin P2P',
                                            'crypto': crypto,
                                            'fiat': FIAT_CURRENCY,
                                            'trade_type': trade_type,
                                            'price': price,
                                            'available_amount': available,
                                            'min_limit': validate_price_data(item.get('minAmount', 0)),
                                            'max_limit': validate_price_data(item.get('maxAmount', 0)),
                                            'payment_methods': item.get('paymentTypes', []),
                                            'merchant_name': clean_merchant_name(item.get('userName', '')),
                                            'completion_rate': float(item.get('completionRate', 0)) * 100,
                                            'orders_completed': item.get('orderCount', 0),
                                            'link': f"https://www.kucoin.com/p2p/trade/{item.get('id', '')}",
                                            'timestamp': datetime.now()
                                        }
                                        offers.append(offer)
                                
                                logger.info(f"Successfully scraped {len(offers)} {trade_type} offers from KuCoin P2P for {crypto}")
                                break
                        except json.JSONDecodeError:
                            logger.warning(f"Invalid JSON response from KuCoin P2P for {crypto} {trade_type}")
                    else:
                        logger.warning(f"HTTP {response.status_code} from KuCoin P2P for {crypto} {trade_type}")
                        
                except requests.exceptions.RequestException as e:
                    logger.warning(f"Request error scraping KuCoin P2P {crypto} {trade_type}, attempt {attempt + 1}: {e}")
                    
                if attempt < MAX_RETRIES - 1:
                    time.sleep(2 ** attempt + random.uniform(0, 1))

        except Exception as e:
            logger.error(f"Error scraping KuCoin P2P {crypto} {trade_type}: {e}")

        return offers

    def scrape_bybit_p2p(self, crypto: str, trade_type: str = 'BUY') -> List[Dict]:
        """
        Basic Bybit P2P scraping implementation
        Note: Bybit P2P API requires special authentication for full access
        """
        offers = []
        platform_key = 'bybit'
        
        try:
            # Apply rate limiting
            if platform_key in self.last_request_times:
                safe_rate_limit(P2P_PLATFORMS[platform_key], self.last_request_times[platform_key])
            
            # Note: Bybit P2P requires authentication, this is a basic implementation
            # that will likely fail but handles it gracefully
            url = P2P_PLATFORMS[platform_key]['api_url']
            
            payload = {
                'tokenId': crypto,  # Crypto symbol
                'currencyId': FIAT_CURRENCY,  # Fiat currency
                'payment': [],  # Payment method filter (empty list)
                'side': '1' if trade_type == 'BUY' else '0',
                'size': P2P_PLATFORMS[platform_key]['max_rows'],
                'page': 1,
                'amount': "",  # Required amount field (empty string)
                'authMaker': False,  # Boolean, not null
                'canTrade': False  # False for non-authenticated users
            }

            headers = self.get_random_headers()
            headers.update({
                'Origin': 'https://www.bybit.com',
                'Referer': 'https://www.bybit.com/fiat',
                'Content-Type': 'application/json'
            })

            for attempt in range(MAX_RETRIES):
                try:
                    self.last_request_times[platform_key] = time.time()
                    response = self.session.post(url, json=payload, headers=headers, timeout=REQUEST_TIMEOUT)
                    
                    if response.status_code == 200:
                        try:
                            data = response.json()
                            # Note: This structure is estimated and may need adjustment
                            if 'result' in data and 'items' in data['result']:
                                for item in data['result']['items']:
                                    price = validate_price_data(item.get('price', 0))
                                    available = validate_price_data(item.get('lastQuantity', 0))
                                    
                                    if price > 0 and available > 0:
                                        offer = {
                                            'platform': 'Bybit P2P',
                                            'crypto': crypto,
                                            'fiat': FIAT_CURRENCY,
                                            'trade_type': trade_type,
                                            'price': price,
                                            'available_amount': available,
                                            'min_limit': validate_price_data(item.get('minAmount', 0)),
                                            'max_limit': validate_price_data(item.get('maxAmount', 0)),
                                            'payment_methods': item.get('payments', []),
                                            'merchant_name': clean_merchant_name(item.get('nickName', '')),
                                            'completion_rate': float(item.get('recentExecuteRate', 0)),
                                            'orders_completed': item.get('recentOrderNum', 0),
                                            'link': f"https://www.bybit.com/fiat/trade/otc/{item.get('id', '')}",
                                            'timestamp': datetime.now()
                                        }
                                        offers.append(offer)
                                
                                logger.info(f"Successfully scraped {len(offers)} {trade_type} offers from Bybit P2P for {crypto}")
                                break
                        except json.JSONDecodeError:
                            logger.warning(f"Invalid JSON response from Bybit P2P for {crypto} {trade_type}")
                    elif response.status_code == 401:
                        logger.warning(f"Bybit P2P requires authentication for {crypto} {trade_type}")
                        break
                    else:
                        logger.warning(f"HTTP {response.status_code} from Bybit P2P for {crypto} {trade_type}")
                        
                except requests.exceptions.RequestException as e:
                    logger.warning(f"Request error scraping Bybit P2P {crypto} {trade_type}, attempt {attempt + 1}: {e}")
                    
                if attempt < MAX_RETRIES - 1:
                    time.sleep(2 ** attempt + random.uniform(0, 1))

        except Exception as e:
            logger.error(f"Error scraping Bybit P2P {crypto} {trade_type}: {e}")

        return offers

    def scrape_platform(self, platform_key: str, crypto: str, trade_type: str) -> List[Dict]:
        """Scrape a specific platform based on platform key"""
        if not P2P_PLATFORMS[platform_key]['enabled']:
            return []
            
        if platform_key == 'binance':
            return self.scrape_binance_p2p(crypto, trade_type)
        elif platform_key == 'okx':
            return self.scrape_okx_p2p(crypto, trade_type)
        elif platform_key == 'kucoin':
            return self.scrape_kucoin_p2p(crypto, trade_type)
        elif platform_key == 'bybit':
            return self.scrape_bybit_p2p(crypto, trade_type)
        else:
            logger.warning(f"Platform {platform_key} not implemented yet")
            return []

    def scrape_all_offers(self) -> List[Dict]:
        """Scrape offers from all enabled platforms with parallel processing"""
        all_offers = []
        
        # Create tasks for parallel execution
        tasks = []
        for platform_key, platform_config in P2P_PLATFORMS.items():
            if platform_config['enabled']:
                for crypto in CRYPTO_CURRENCIES:
                    for trade_type in ['BUY', 'SELL']:
                        tasks.append((platform_key, crypto, trade_type))
        
        # Execute tasks with limited concurrency to avoid overwhelming servers
        with ThreadPoolExecutor(max_workers=3) as executor:
            future_to_task = {
                executor.submit(self.scrape_platform, platform_key, crypto, trade_type): (platform_key, crypto, trade_type)
                for platform_key, crypto, trade_type in tasks
            }
            
            for future in as_completed(future_to_task):
                platform_key, crypto, trade_type = future_to_task[future]
                try:
                    offers = future.result()
                    all_offers.extend(offers)
                    logger.info(f"Completed scraping {platform_key} {crypto} {trade_type}: {len(offers)} offers")
                except Exception as e:
                    logger.error(f"Error scraping {platform_key} {crypto} {trade_type}: {e}")
        
        logger.info(f"Total offers scraped: {len(all_offers)}")
        return all_offers

    def get_market_data(self) -> pd.DataFrame:
        """Get current market data and return as DataFrame"""
        offers = self.scrape_all_offers()

        if offers:
            df = pd.DataFrame(offers)
            # Filter out invalid offers
            df = filter_valid_offers(df)
            logger.info(f"Returning {len(df)} valid offers after filtering")
            return df
        else:
            # Return empty DataFrame with expected columns
            columns = [
                'platform', 'crypto', 'fiat', 'trade_type', 'price',
                'available_amount', 'min_limit', 'max_limit', 'payment_methods',
                'merchant_name', 'completion_rate', 'orders_completed', 'link', 'timestamp'
            ]
            return pd.DataFrame(data=None, columns=columns)

if __name__ == "__main__":
    scraper = P2PScraper()
    data = scraper.get_market_data()
    print(f"Scraped {len(data)} offers")
    if not data.empty:
        print(data.head())
        print("\nPlatforms found:")
        print(data['platform'].value_counts())
        print("\nCryptos found:")
        print(data['crypto'].value_counts())
