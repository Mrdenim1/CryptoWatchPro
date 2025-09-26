"""
Enhanced data processing functions for P2P market analysis with corrected spread calculations
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta
import json
import logging

from config import MAX_HISTORICAL_RECORDS, HISTORICAL_DATA_FILE
from utils import calculate_profit_potential, get_market_depth

logger = logging.getLogger(__name__)

class P2PDataProcessor:
    def __init__(self):
        self.historical_data = []
        self.historical_spreads = []
        self.load_historical_data()

    def load_historical_data(self):
        """Load historical data from file"""
        try:
            with open(HISTORICAL_DATA_FILE, 'r') as f:
                data = json.load(f)
                # Convert back to DataFrame format if needed
                self.historical_spreads = data.get('spreads', [])
        except FileNotFoundError:
            logger.info("No historical data file found, starting fresh")
        except Exception as e:
            logger.error(f"Error loading historical data: {e}")

    def save_historical_data(self):
        """Save historical data to file"""
        try:
            data = {
                'spreads': self.historical_spreads[-MAX_HISTORICAL_RECORDS:],  # Keep only recent data
                'last_updated': datetime.now().isoformat()
            }
            with open(HISTORICAL_DATA_FILE, 'w') as f:
                json.dump(data, f, default=str)
        except Exception as e:
            logger.error(f"Error saving historical data: {e}")

    def add_data(self, df: pd.DataFrame):
        """Add new data to historical records"""
        if not df.empty:
            # Add timestamp if not present
            if 'scrape_timestamp' not in df.columns:
                df['scrape_timestamp'] = datetime.now()

            self.historical_data.append(df.copy())

            # Keep only last 100 records to avoid memory issues
            if len(self.historical_data) > 100:
                self.historical_data = self.historical_data[-100:]

    def calculate_spreads(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate CORRECTED spreads for arbitrage opportunities
        For arbitrage, we want: Buy Low (from one source) -> Sell High (to another)
        Positive spread = Profit opportunity
        """
        if df.empty:
            return pd.DataFrame()

        spreads = []

        for crypto in df['crypto'].unique():
            crypto_data = df[df['crypto'] == crypto]

            # Separate buy and sell offers
            buy_offers = crypto_data[crypto_data['trade_type'] == 'BUY'].copy()
            sell_offers = crypto_data[crypto_data['trade_type'] == 'SELL'].copy()

            if len(buy_offers) > 0 and len(sell_offers) > 0:
                # For arbitrage:
                # - We want to SELL to buyers (BUY orders) at the HIGHEST price
                # - We want to BUY from sellers (SELL orders) at the LOWEST price
                # - Profit = Highest_Buy_Price - Lowest_Sell_Price

                # Find the highest BUY price (where we can sell our crypto)
                highest_buy_price = buy_offers['price'].max()
                best_buy_offer = buy_offers[buy_offers['price'] == highest_buy_price].iloc[0]

                # Find the lowest SELL price (where we can buy crypto)
                lowest_sell_price = sell_offers['price'].min()
                best_sell_offer = sell_offers[sell_offers['price'] == lowest_sell_price].iloc[0]

                # Calculate spread: Can we buy low and sell high?
                spread_absolute = highest_buy_price - lowest_sell_price
                spread_percentage = (spread_absolute / lowest_sell_price) * 100 if lowest_sell_price > 0 else 0

                # Only include profitable spreads (positive spreads)
                if spread_absolute > 0:
                    # Calculate available amount for arbitrage (limited by smaller of the two offers)
                    max_arbitrage_amount = min(float(best_buy_offer['available_amount']), 
                                             float(best_sell_offer['available_amount']))

                    # Calculate profit potential
                    profit_info = calculate_profit_potential(
                        float(lowest_sell_price), 
                        float(highest_buy_price), 
                        float(max_arbitrage_amount)
                    )

                    spread_data = {
                        'crypto': crypto,
                        'buy_from_price': float(lowest_sell_price),  # Price where we BUY
                        'sell_to_price': float(highest_buy_price),   # Price where we SELL
                        'spread_absolute': float(spread_absolute),
                        'spread_percentage': float(spread_percentage),
                        'buy_from_merchant': best_sell_offer['merchant_name'],  # Where we buy from
                        'sell_to_merchant': best_buy_offer['merchant_name'],    # Where we sell to
                        'buy_from_platform': best_sell_offer['platform'],
                        'sell_to_platform': best_buy_offer['platform'],
                        'buy_from_link': best_sell_offer['link'],
                        'sell_to_link': best_buy_offer['link'],
                        'max_arbitrage_amount': float(max_arbitrage_amount),
                        'buy_available': float(best_sell_offer['available_amount']),
                        'sell_available': float(best_buy_offer['available_amount']),
                        'profit_potential': float(profit_info['absolute_profit']),
                        'roi_percentage': float(profit_info['roi']),
                        'buy_min_limit': best_sell_offer['min_limit'],
                        'buy_max_limit': best_sell_offer['max_limit'],
                        'sell_min_limit': best_buy_offer['min_limit'],
                        'sell_max_limit': best_buy_offer['max_limit'],
                        'timestamp': datetime.now()
                    }

                    spreads.append(spread_data)

                    # Also check cross-platform opportunities
                    self._find_cross_platform_spreads(crypto_data, spreads)

        spreads_df = pd.DataFrame(spreads)
        
        # Store in historical data
        if not spreads_df.empty:
            for _, row in spreads_df.iterrows():
                self.historical_spreads.append(row.to_dict())
            
            # Keep only recent historical data
            if len(self.historical_spreads) > MAX_HISTORICAL_RECORDS:
                self.historical_spreads = self.historical_spreads[-MAX_HISTORICAL_RECORDS:]
            
            # Save to file periodically
            if len(self.historical_spreads) % 10 == 0:  # Save every 10 new records
                self.save_historical_data()

        return spreads_df

    def _find_cross_platform_spreads(self, crypto_data: pd.DataFrame, spreads: List[Dict]):
        """Find arbitrage opportunities between different platforms"""
        platforms = crypto_data['platform'].unique()
        
        if len(platforms) < 2:
            return  # Need at least 2 platforms for cross-platform arbitrage
        
        # Check each platform combination
        for i, platform1 in enumerate(platforms):
            for platform2 in platforms[i+1:]:
                platform1_data = crypto_data[crypto_data['platform'] == platform1]
                platform2_data = crypto_data[crypto_data['platform'] == platform2]
                
                # Find buy/sell opportunities between platforms
                self._analyze_platform_pair(platform1_data, platform2_data, spreads)

    def _analyze_platform_pair(self, platform1_data: pd.DataFrame, platform2_data: pd.DataFrame, spreads: List[Dict]):
        """Analyze arbitrage opportunities between two platforms"""
        # Platform 1 SELL offers (where we can buy) vs Platform 2 BUY offers (where we can sell)
        p1_sells = platform1_data[platform1_data['trade_type'] == 'SELL']
        p2_buys = platform2_data[platform2_data['trade_type'] == 'BUY']
        
        if not p1_sells.empty and not p2_buys.empty:
            min_sell_p1 = p1_sells.loc[p1_sells['price'].idxmin()]
            max_buy_p2 = p2_buys.loc[p2_buys['price'].idxmax()]
            
            spread = max_buy_p2['price'] - min_sell_p1['price']
            if spread > 0:
                self._add_cross_platform_spread(min_sell_p1, max_buy_p2, spread, spreads)
        
        # Platform 2 SELL offers vs Platform 1 BUY offers
        p2_sells = platform2_data[platform2_data['trade_type'] == 'SELL']
        p1_buys = platform1_data[platform1_data['trade_type'] == 'BUY']
        
        if not p2_sells.empty and not p1_buys.empty:
            min_sell_p2 = p2_sells.loc[p2_sells['price'].idxmin()]
            max_buy_p1 = p1_buys.loc[p1_buys['price'].idxmax()]
            
            spread = max_buy_p1['price'] - min_sell_p2['price']
            if spread > 0:
                self._add_cross_platform_spread(min_sell_p2, max_buy_p1, spread, spreads)

    def _add_cross_platform_spread(self, buy_from_offer: pd.Series, sell_to_offer: pd.Series, spread: float, spreads: List[Dict]):
        """Add a cross-platform arbitrage opportunity"""
        spread_percentage = (spread / buy_from_offer['price']) * 100 if buy_from_offer['price'] > 0 else 0
        max_amount = min(buy_from_offer['available_amount'], sell_to_offer['available_amount'])
        
        profit_info = calculate_profit_potential(
            buy_from_offer['price'], 
            sell_to_offer['price'], 
            max_amount
        )
        
        spread_data = {
            'crypto': buy_from_offer['crypto'],
            'buy_from_price': buy_from_offer['price'],
            'sell_to_price': sell_to_offer['price'],
            'spread_absolute': spread,
            'spread_percentage': spread_percentage,
            'buy_from_merchant': buy_from_offer['merchant_name'],
            'sell_to_merchant': sell_to_offer['merchant_name'],
            'buy_from_platform': buy_from_offer['platform'],
            'sell_to_platform': sell_to_offer['platform'],
            'buy_from_link': buy_from_offer['link'],
            'sell_to_link': sell_to_offer['link'],
            'max_arbitrage_amount': max_amount,
            'buy_available': buy_from_offer['available_amount'],
            'sell_available': sell_to_offer['available_amount'],
            'profit_potential': profit_info['absolute_profit'],
            'roi_percentage': profit_info['roi'],
            'buy_min_limit': buy_from_offer['min_limit'],
            'buy_max_limit': buy_from_offer['max_limit'],
            'sell_min_limit': sell_to_offer['min_limit'],
            'sell_max_limit': sell_to_offer['max_limit'],
            'arbitrage_type': 'Cross-Platform',
            'timestamp': datetime.now()
        }
        
        spreads.append(spread_data)

    def get_top_spreads(self, df: pd.DataFrame, top_n: int = 10) -> pd.DataFrame:
        """Get top spreads by percentage"""
        if df.empty:
            return pd.DataFrame()

        return df.nlargest(top_n, 'spread_percentage')

    def get_arbitrage_opportunities(self, spreads_df: pd.DataFrame, 
                                  min_spread_percentage: float = 0.5,
                                  min_profit_amount: float = 0) -> pd.DataFrame:
        """Get viable arbitrage opportunities above minimum thresholds"""
        if spreads_df.empty:
            return pd.DataFrame()

        # Filter based on criteria
        opportunities = spreads_df[
            (spreads_df['spread_percentage'] >= min_spread_percentage) &
            (spreads_df['profit_potential'] >= min_profit_amount) &
            (spreads_df['spread_absolute'] > 0)  # Only positive spreads
        ]

        return opportunities.sort_values(['spread_percentage', 'profit_potential'], ascending=[False, False])

    def get_market_summary(self, df: pd.DataFrame) -> Dict:
        """Get comprehensive market summary statistics"""
        if df.empty:
            return {
                'total_offers': 0,
                'unique_merchants': 0,
                'unique_platforms': 0,
                'avg_completion_rate': 0,
                'price_ranges': {},
                'platform_distribution': {},
                'market_depth': {}
            }

        summary = {
            'total_offers': len(df),
            'unique_merchants': df['merchant_name'].nunique(),
            'unique_platforms': df['platform'].nunique(),
            'avg_completion_rate': df['completion_rate'].mean(),
            'last_update': datetime.now(),
            'price_ranges': {},
            'platform_distribution': {},
            'market_depth': {}
        }

        # Platform distribution
        summary['platform_distribution'] = df['platform'].value_counts().to_dict()

        # Price ranges by crypto and trade type
        for crypto in df['crypto'].unique():
            crypto_data = df[df['crypto'] == crypto]
            summary['price_ranges'][crypto] = {}
            
            for trade_type in crypto_data['trade_type'].unique():
                type_data = crypto_data[crypto_data['trade_type'] == trade_type]
                summary['price_ranges'][crypto][trade_type] = {
                    'min': type_data['price'].min(),
                    'max': type_data['price'].max(),
                    'avg': type_data['price'].mean(),
                    'median': type_data['price'].median(),
                    'count': len(type_data),
                    'total_available': type_data['available_amount'].sum()
                }

        # Market depth analysis
        for crypto in df['crypto'].unique():
            crypto_data = df[df['crypto'] == crypto]
            buy_offers = crypto_data[crypto_data['trade_type'] == 'BUY']
            sell_offers = crypto_data[crypto_data['trade_type'] == 'SELL']
            
            summary['market_depth'][crypto] = {
                'buy_depth': get_market_depth(buy_offers),
                'sell_depth': get_market_depth(sell_offers)
            }

        return summary

    def get_historical_spreads(self) -> pd.DataFrame:
        """Get historical spread data for trend analysis"""
        if not self.historical_spreads:
            return pd.DataFrame()

        try:
            df = pd.DataFrame(self.historical_spreads)
            # Convert timestamp strings back to datetime if needed
            if 'timestamp' in df.columns:
                df['timestamp'] = pd.to_datetime(df['timestamp'])
            return df
        except Exception as e:
            logger.error(f"Error creating historical spreads DataFrame: {e}")
            return pd.DataFrame()

    def get_spread_trends(self, crypto: str = None, hours: int = 24) -> pd.DataFrame:
        """Get spread trends for the last N hours"""
        historical_df = self.get_historical_spreads()
        
        if historical_df.empty:
            return pd.DataFrame()
        
        # Filter by time window
        cutoff_time = datetime.now() - timedelta(hours=hours)
        recent_data = historical_df[historical_df['timestamp'] >= cutoff_time]
        
        # Filter by crypto if specified
        if crypto:
            recent_data = recent_data[recent_data['crypto'] == crypto]
        
        return recent_data.sort_values('timestamp')

    def calculate_market_efficiency(self, df: pd.DataFrame) -> Dict[str, float]:
        """Calculate market efficiency metrics"""
        if df.empty:
            return {}
        
        efficiency_metrics = {}
        
        for crypto in df['crypto'].unique():
            crypto_data = df[df['crypto'] == crypto]
            buy_offers = crypto_data[crypto_data['trade_type'] == 'BUY']
            sell_offers = crypto_data[crypto_data['trade_type'] == 'SELL']
            
            if not buy_offers.empty and not sell_offers.empty:
                # Price spread analysis
                max_buy = buy_offers['price'].max()
                min_sell = sell_offers['price'].min()
                avg_price = crypto_data['price'].mean()
                
                # Calculate metrics
                bid_ask_spread = max_buy - min_sell if max_buy > min_sell else 0
                spread_percentage = (bid_ask_spread / avg_price) * 100 if avg_price > 0 else 0
                
                # Price volatility
                price_std = crypto_data['price'].std()
                volatility = (price_std / avg_price) * 100 if avg_price > 0 else 0
                
                efficiency_metrics[crypto] = {
                    'bid_ask_spread': bid_ask_spread,
                    'spread_percentage': spread_percentage,
                    'volatility': volatility,
                    'avg_price': avg_price,
                    'total_volume': crypto_data['available_amount'].sum(),
                    'offer_count': len(crypto_data)
                }
        
        return efficiency_metrics

if __name__ == "__main__":
    # Test the processor with corrected spread calculation
    processor = P2PDataProcessor()

    # Create sample data for testing
    sample_data = pd.DataFrame([
        # SELL offers (where we can BUY crypto)
        {'crypto': 'USDT', 'trade_type': 'SELL', 'price': 3.70, 'merchant_name': 'Seller1', 'link': 'link1', 'available_amount': 1000, 'platform': 'Binance P2P', 'completion_rate': 95, 'min_limit': 100, 'max_limit': 5000},
        {'crypto': 'USDT', 'trade_type': 'SELL', 'price': 3.72, 'merchant_name': 'Seller2', 'link': 'link2', 'available_amount': 500, 'platform': 'OKX P2P', 'completion_rate': 90, 'min_limit': 200, 'max_limit': 3000},
        
        # BUY offers (where we can SELL crypto)
        {'crypto': 'USDT', 'trade_type': 'BUY', 'price': 3.75, 'merchant_name': 'Buyer1', 'link': 'link3', 'available_amount': 800, 'platform': 'Binance P2P', 'completion_rate': 92, 'min_limit': 150, 'max_limit': 4000},
        {'crypto': 'USDT', 'trade_type': 'BUY', 'price': 3.77, 'merchant_name': 'Buyer2', 'link': 'link4', 'available_amount': 600, 'platform': 'KuCoin P2P', 'completion_rate': 88, 'min_limit': 300, 'max_limit': 2000},
    ])

    spreads = processor.calculate_spreads(sample_data)
    print("Corrected spreads calculation:")
    print(spreads)
    
    if not spreads.empty:
        print(f"\nBest opportunity:")
        print(f"Buy USDT at {spreads.iloc[0]['buy_from_price']} from {spreads.iloc[0]['buy_from_merchant']}")
        print(f"Sell USDT at {spreads.iloc[0]['sell_to_price']} to {spreads.iloc[0]['sell_to_merchant']}")
        print(f"Spread: {spreads.iloc[0]['spread_percentage']:.2f}%")
        print(f"Profit potential: {spreads.iloc[0]['profit_potential']:.2f} PEN")
