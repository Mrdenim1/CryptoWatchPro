"""
Alert system for monitoring high-profit arbitrage opportunities
"""

import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
import pandas as pd
import logging

from config import DEFAULT_MIN_SPREAD_ALERT, DEFAULT_MIN_PROFIT_ALERT, ALERT_CHECK_INTERVAL, ALERTS_LOG_FILE
from utils import format_currency, format_percentage

logger = logging.getLogger(__name__)

class AlertSystem:
    def __init__(self):
        self.alert_thresholds = {
            'min_spread_percentage': DEFAULT_MIN_SPREAD_ALERT,
            'min_profit_amount': DEFAULT_MIN_PROFIT_ALERT,
            'min_roi_percentage': 1.0
        }
        self.alert_history = []
        self.active_alerts = {}
        self.callbacks = []  # Functions to call when alerts are triggered
        self.load_alert_history()

    def load_alert_history(self):
        """Load alert history from file"""
        try:
            with open(ALERTS_LOG_FILE, 'r') as f:
                data = json.load(f)
                self.alert_history = data.get('alerts', [])
        except FileNotFoundError:
            logger.info("No alert history file found, starting fresh")
        except Exception as e:
            logger.error(f"Error loading alert history: {e}")

    def save_alert_history(self):
        """Save alert history to file"""
        try:
            # Keep only last 1000 alerts to prevent file from growing too large
            recent_alerts = self.alert_history[-1000:]
            
            data = {
                'alerts': recent_alerts,
                'last_updated': datetime.now().isoformat(),
                'total_alerts': len(self.alert_history)
            }
            with open(ALERTS_LOG_FILE, 'w') as f:
                json.dump(data, f, default=str, indent=2)
        except Exception as e:
            logger.error(f"Error saving alert history: {e}")

    def set_thresholds(self, min_spread_percentage: Optional[float] = None, 
                      min_profit_amount: Optional[float] = None,
                      min_roi_percentage: Optional[float] = None):
        """Update alert thresholds"""
        if min_spread_percentage is not None:
            self.alert_thresholds['min_spread_percentage'] = min_spread_percentage
        if min_profit_amount is not None:
            self.alert_thresholds['min_profit_amount'] = min_profit_amount
        if min_roi_percentage is not None:
            self.alert_thresholds['min_roi_percentage'] = min_roi_percentage
            
        logger.info(f"Alert thresholds updated: {self.alert_thresholds}")

    def add_callback(self, callback: Callable):
        """Add a callback function to be called when alerts are triggered"""
        self.callbacks.append(callback)

    def check_opportunities(self, spreads_df: pd.DataFrame) -> List[Dict]:
        """Check for alert-worthy arbitrage opportunities"""
        if spreads_df.empty:
            return []

        triggered_alerts = []
        current_time = datetime.now()

        # Filter opportunities that meet alert criteria
        high_value_opportunities = spreads_df[
            (spreads_df['spread_percentage'] >= self.alert_thresholds['min_spread_percentage']) &
            (spreads_df['profit_potential'] >= self.alert_thresholds['min_profit_amount']) &
            (spreads_df['roi_percentage'] >= self.alert_thresholds['min_roi_percentage'])
        ]

        for _, opportunity in high_value_opportunities.iterrows():
            alert_key = f"{opportunity['crypto']}_{opportunity['buy_from_platform']}_{opportunity['sell_to_platform']}"
            
            # Check if this is a new alert or if enough time has passed since last alert
            should_alert = True
            if alert_key in self.active_alerts:
                last_alert_time = self.active_alerts[alert_key]['last_triggered']
                time_diff = current_time - last_alert_time
                
                # Don't spam alerts - wait at least 10 minutes between similar alerts
                if time_diff < timedelta(minutes=10):
                    should_alert = False
                    
                # But do alert if the spread has increased significantly
                last_spread = self.active_alerts[alert_key]['spread_percentage']
                if opportunity['spread_percentage'] > last_spread * 1.5:  # 50% increase
                    should_alert = True

            if should_alert:
                alert_data = self._create_alert(opportunity)
                triggered_alerts.append(alert_data)
                
                # Update active alerts
                self.active_alerts[alert_key] = {
                    'last_triggered': current_time,
                    'spread_percentage': opportunity['spread_percentage'],
                    'profit_potential': opportunity['profit_potential']
                }
                
                # Add to history
                self.alert_history.append(alert_data)
                
                # Trigger callbacks
                for callback in self.callbacks:
                    try:
                        callback(alert_data)
                    except Exception as e:
                        logger.error(f"Error in alert callback: {e}")

        if triggered_alerts:
            self.save_alert_history()
            logger.info(f"Triggered {len(triggered_alerts)} new alerts")

        return triggered_alerts

    def _create_alert(self, opportunity: pd.Series) -> Dict:
        """Create an alert dictionary from an opportunity"""
        return {
            'id': f"alert_{int(time.time())}_{opportunity['crypto']}",
            'timestamp': datetime.now().isoformat(),
            'crypto': opportunity['crypto'],
            'alert_type': 'HIGH_PROFIT_ARBITRAGE',
            'spread_percentage': opportunity['spread_percentage'],
            'profit_potential': opportunity['profit_potential'],
            'roi_percentage': opportunity['roi_percentage'],
            'buy_from': {
                'platform': opportunity['buy_from_platform'],
                'merchant': opportunity['buy_from_merchant'],
                'price': opportunity['buy_from_price'],
                'link': opportunity['buy_from_link']
            },
            'sell_to': {
                'platform': opportunity['sell_to_platform'],
                'merchant': opportunity['sell_to_merchant'],
                'price': opportunity['sell_to_price'],
                'link': opportunity['sell_to_link']
            },
            'max_amount': opportunity['max_arbitrage_amount'],
            'urgency': self._calculate_urgency(opportunity),
            'message': self._create_alert_message(opportunity)
        }

    def _calculate_urgency(self, opportunity: pd.Series) -> str:
        """Calculate alert urgency level"""
        spread = opportunity['spread_percentage']
        profit = opportunity['profit_potential']
        
        if spread >= 5.0 and profit >= 100:
            return 'CRITICAL'
        elif spread >= 3.0 and profit >= 50:
            return 'HIGH'
        elif spread >= 2.0 and profit >= 20:
            return 'MEDIUM'
        else:
            return 'LOW'

    def _create_alert_message(self, opportunity: pd.Series) -> str:
        """Create a human-readable alert message"""
        return (
            f"🚨 HIGH PROFIT OPPORTUNITY DETECTED! 🚨\n\n"
            f"💰 {opportunity['crypto']} Arbitrage Opportunity\n"
            f"📊 Spread: {format_percentage(float(opportunity['spread_percentage']), False)}\n"
            f"💵 Profit Potential: {format_currency(float(opportunity['profit_potential']))}\n"
            f"📈 ROI: {opportunity['roi_percentage']:.2f}%\n\n"
            f"🔄 Action Plan:\n"
            f"1️⃣ BUY {opportunity['crypto']} at {format_currency(float(opportunity['buy_from_price']))}\n"
            f"   📱 Platform: {opportunity['buy_from_platform']}\n"
            f"   👤 Merchant: {opportunity['buy_from_merchant']}\n\n"
            f"2️⃣ SELL {opportunity['crypto']} at {format_currency(float(opportunity['sell_to_price']))}\n"
            f"   📱 Platform: {opportunity['sell_to_platform']}\n"
            f"   👤 Merchant: {opportunity['sell_to_merchant']}\n\n"
            f"⚡ Max Amount: {opportunity['max_arbitrage_amount']:.0f} {opportunity['crypto']}\n"
            f"⏰ Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )

    def get_recent_alerts(self, hours: int = 24) -> List[Dict]:
        """Get alerts from the last N hours"""
        if not self.alert_history:
            return []

        cutoff_time = datetime.now() - timedelta(hours=hours)
        recent_alerts = []

        for alert in self.alert_history:
            try:
                alert_time = datetime.fromisoformat(alert['timestamp'])
                if alert_time >= cutoff_time:
                    recent_alerts.append(alert)
            except Exception as e:
                logger.error(f"Error parsing alert timestamp: {e}")

        return sorted(recent_alerts, key=lambda x: x['timestamp'], reverse=True)

    def get_alert_statistics(self) -> Dict:
        """Get statistics about alert history"""
        if not self.alert_history:
            return {
                'total_alerts': 0,
                'alerts_last_24h': 0,
                'alerts_last_week': 0,
                'avg_profit_potential': 0,
                'avg_spread_percentage': 0,
                'top_crypto': None,
                'urgency_distribution': {}
            }

        now = datetime.now()
        last_24h = now - timedelta(hours=24)
        last_week = now - timedelta(weeks=1)

        alerts_24h = 0
        alerts_week = 0
        profits = []
        spreads = []
        cryptos = []
        urgency_counts = {}

        for alert in self.alert_history:
            try:
                alert_time = datetime.fromisoformat(alert['timestamp'])
                
                if alert_time >= last_24h:
                    alerts_24h += 1
                if alert_time >= last_week:
                    alerts_week += 1
                
                profits.append(alert['profit_potential'])
                spreads.append(alert['spread_percentage'])
                cryptos.append(alert['crypto'])
                
                urgency = alert.get('urgency', 'LOW')
                urgency_counts[urgency] = urgency_counts.get(urgency, 0) + 1
                
            except Exception as e:
                logger.error(f"Error processing alert for statistics: {e}")

        # Find most common crypto
        if cryptos:
            crypto_counts = {}
            for crypto in cryptos:
                crypto_counts[crypto] = crypto_counts.get(crypto, 0) + 1
            top_crypto = max(crypto_counts, key=crypto_counts.get)
        else:
            top_crypto = None

        return {
            'total_alerts': len(self.alert_history),
            'alerts_last_24h': alerts_24h,
            'alerts_last_week': alerts_week,
            'avg_profit_potential': sum(profits) / len(profits) if profits else 0,
            'avg_spread_percentage': sum(spreads) / len(spreads) if spreads else 0,
            'top_crypto': top_crypto,
            'urgency_distribution': urgency_counts
        }

    def clear_old_alerts(self, days: int = 30):
        """Clear alerts older than specified days"""
        if not self.alert_history:
            return

        cutoff_time = datetime.now() - timedelta(days=days)
        original_count = len(self.alert_history)
        
        self.alert_history = [
            alert for alert in self.alert_history
            if datetime.fromisoformat(alert['timestamp']) >= cutoff_time
        ]
        
        cleared_count = original_count - len(self.alert_history)
        if cleared_count > 0:
            logger.info(f"Cleared {cleared_count} old alerts")
            self.save_alert_history()

# Example callback function for Streamlit integration
def streamlit_alert_callback(alert_data: Dict):
    """Example callback for displaying alerts in Streamlit"""
    import streamlit as st
    
    urgency_colors = {
        'CRITICAL': '🔴',
        'HIGH': '🟠', 
        'MEDIUM': '🟡',
        'LOW': '🟢'
    }
    
    urgency_icon = urgency_colors.get(alert_data['urgency'], '⚪')
    
    st.toast(
        f"{urgency_icon} {alert_data['crypto']} Arbitrage Alert!\n"
        f"Spread: {alert_data['spread_percentage']:.2f}% | "
        f"Profit: {format_currency(alert_data['profit_potential'])}",
        icon="🚨"
    )

if __name__ == "__main__":
    # Test the alert system
    alert_system = AlertSystem()
    alert_system.set_thresholds(min_spread_percentage=1.0, min_profit_amount=5.0)
    
    # Create sample opportunity data
    sample_opportunity = pd.Series({
        'crypto': 'USDT',
        'spread_percentage': 2.5,
        'profit_potential': 15.0,
        'roi_percentage': 2.1,
        'buy_from_platform': 'Binance P2P',
        'sell_to_platform': 'OKX P2P',
        'buy_from_merchant': 'Seller123',
        'sell_to_merchant': 'Buyer456',
        'buy_from_price': 3.70,
        'sell_to_price': 3.75,
        'buy_from_link': 'https://example.com/buy',
        'sell_to_link': 'https://example.com/sell',
        'max_arbitrage_amount': 1000
    })
    
    # Test alert creation
    sample_df = pd.DataFrame([sample_opportunity])
    alerts = alert_system.check_opportunities(sample_df)
    
    print(f"Generated {len(alerts)} alerts")
    if alerts:
        print("Sample alert message:")
        print(alerts[0]['message'])
