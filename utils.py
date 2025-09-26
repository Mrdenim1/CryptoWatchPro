"""
Utility functions for the P2P monitoring application
"""

import time
import random
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import pandas as pd

def format_currency(amount: float, currency: str = "PEN") -> str:
    """Format currency with proper symbols"""
    if currency == "PEN":
        return f"S/ {amount:.4f}"
    elif currency in ["USD", "USDT", "USDC"]:
        return f"${amount:.4f}"
    elif currency == "BTC":
        return f"₿ {amount:.8f}"
    elif currency == "ETH":
        return f"Ξ {amount:.6f}"
    else:
        return f"{amount:.4f} {currency}"

def format_percentage(value: float, use_colors: bool = True) -> str:
    """Format percentage with optional color coding"""
    if not use_colors:
        return f"{value:.2f}%"
    
    if value >= 2.0:
        return f"🟢 {value:.2f}%"
    elif value >= 1.0:
        return f"🟡 {value:.2f}%"
    elif value >= 0.5:
        return f"🟠 {value:.2f}%"
    else:
        return f"🔴 {value:.2f}%"

def format_timestamp(timestamp: datetime) -> str:
    """Format timestamp for display"""
    now = datetime.now()
    diff = now - timestamp
    
    if diff.total_seconds() < 60:
        return f"{int(diff.total_seconds())}s ago"
    elif diff.total_seconds() < 3600:
        return f"{int(diff.total_seconds() / 60)}m ago"
    elif diff.total_seconds() < 86400:
        return f"{int(diff.total_seconds() / 3600)}h ago"
    else:
        return timestamp.strftime("%Y-%m-%d %H:%M")

def calculate_profit_potential(buy_price: float, sell_price: float, amount: float) -> Dict[str, float]:
    """Calculate profit potential for an arbitrage opportunity"""
    if buy_price <= 0 or sell_price <= 0 or amount <= 0:
        return {"absolute_profit": 0, "percentage_profit": 0, "roi": 0}
    
    # Cost to buy
    total_cost = buy_price * amount
    
    # Revenue from selling
    total_revenue = sell_price * amount
    
    # Absolute profit
    absolute_profit = total_revenue - total_cost
    
    # Percentage profit relative to investment
    percentage_profit = (absolute_profit / total_cost) * 100 if total_cost > 0 else 0
    
    # ROI calculation
    roi = (absolute_profit / total_cost) * 100 if total_cost > 0 else 0
    
    return {
        "absolute_profit": absolute_profit,
        "percentage_profit": percentage_profit,
        "roi": roi,
        "total_cost": total_cost,
        "total_revenue": total_revenue
    }

def safe_rate_limit(platform_config: Dict[str, Any], last_request_time: Optional[float] = None) -> None:
    """Apply rate limiting based on platform configuration"""
    if last_request_time is None:
        time.sleep(platform_config.get('rate_limit', 1.0))
        return
    
    elapsed = time.time() - last_request_time
    required_delay = platform_config.get('rate_limit', 1.0)
    
    if elapsed < required_delay:
        sleep_time = required_delay - elapsed + random.uniform(0, 0.5)  # Add some randomness
        time.sleep(sleep_time)

def clean_merchant_name(name: str) -> str:
    """Clean and standardize merchant names"""
    if not name:
        return "Unknown"
    
    # Remove extra whitespace
    name = name.strip()
    
    # Limit length
    if len(name) > 20:
        name = name[:17] + "..."
    
    return name

def validate_price_data(price: Any) -> float:
    """Validate and convert price data to float"""
    try:
        price_float = float(price)
        if price_float <= 0:
            return 0.0
        return price_float
    except (ValueError, TypeError):
        return 0.0

def filter_valid_offers(df: pd.DataFrame) -> pd.DataFrame:
    """Filter out invalid offers based on basic validation"""
    if df.empty:
        return df
    
    # Filter out offers with invalid prices
    df = df[df['price'] > 0]
    
    # Filter out offers with no available amount
    df = df[df['available_amount'] > 0]
    
    # Filter out offers with very low completion rates (likely fake)
    df = df[df['completion_rate'] >= 50]
    
    # Filter out duplicate offers (same merchant, price, amount)
    df = df.drop_duplicates(subset=['platform', 'merchant_name', 'price', 'available_amount'], keep='first')
    
    return df

def calculate_weighted_average_price(offers: pd.DataFrame, amount_col: str = 'available_amount') -> float:
    """Calculate weighted average price based on available amounts"""
    if offers.empty:
        return 0.0
    
    total_amount = offers[amount_col].sum()
    if total_amount == 0:
        return offers['price'].mean()
    
    weighted_sum = (offers['price'] * offers[amount_col]).sum()
    return float(weighted_sum / total_amount)

def get_market_depth(offers: pd.DataFrame, depth_levels: List[float] = [100, 500, 1000, 5000]) -> Dict[float, Dict[str, float]]:
    """Calculate market depth at different amount levels"""
    depth_info = {}
    
    for level in depth_levels:
        available_offers = offers[offers['available_amount'] >= level]
        if not available_offers.empty:
            depth_info[level] = {
                'count': len(available_offers),
                'avg_price': available_offers['price'].mean(),
                'best_price': available_offers['price'].min() if len(available_offers) > 0 else 0,
                'total_available': available_offers['available_amount'].sum()
            }
        else:
            depth_info[level] = {
                'count': 0,
                'avg_price': 0,
                'best_price': 0,
                'total_available': 0
            }
    
    return depth_info
