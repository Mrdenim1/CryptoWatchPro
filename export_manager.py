"""
Export manager for saving arbitrage data and opportunities
"""

import pandas as pd
import json
import csv
from datetime import datetime
from typing import Dict, List, Optional
import logging
from io import BytesIO, StringIO

from config import EXPORT_FORMATS, MAX_EXPORT_RECORDS
from utils import format_currency

logger = logging.getLogger(__name__)

class ExportManager:
    def __init__(self):
        self.supported_formats = EXPORT_FORMATS

    def export_spreads_data(self, spreads_df: pd.DataFrame, format: str = 'CSV') -> bytes:
        """Export spreads data in the specified format"""
        if spreads_df.empty:
            raise ValueError("No data to export")

        # Limit the number of records to export
        if len(spreads_df) > MAX_EXPORT_RECORDS:
            spreads_df = spreads_df.head(MAX_EXPORT_RECORDS)
            logger.warning(f"Limited export to {MAX_EXPORT_RECORDS} records")

        # Prepare data for export
        export_data = self._prepare_spreads_for_export(spreads_df)

        if format.upper() == 'CSV':
            return self._export_to_csv(export_data)
        elif format.upper() == 'JSON':
            return self._export_to_json(export_data)
        elif format.upper() == 'EXCEL':
            return self._export_to_excel(export_data)
        else:
            raise ValueError(f"Unsupported export format: {format}")

    def export_historical_data(self, historical_df: pd.DataFrame, format: str = 'CSV') -> bytes:
        """Export historical data in the specified format"""
        if historical_df.empty:
            raise ValueError("No historical data to export")

        # Limit records and sort by timestamp
        historical_df = historical_df.sort_values('timestamp', ascending=False)
        if len(historical_df) > MAX_EXPORT_RECORDS:
            historical_df = historical_df.head(MAX_EXPORT_RECORDS)

        # Prepare data for export
        export_data = self._prepare_historical_for_export(historical_df)

        if format.upper() == 'CSV':
            return self._export_to_csv(export_data)
        elif format.upper() == 'JSON':
            return self._export_to_json(export_data)
        elif format.upper() == 'EXCEL':
            return self._export_to_excel(export_data)
        else:
            raise ValueError(f"Unsupported export format: {format}")

    def export_market_summary(self, market_data: pd.DataFrame, summary_stats: Dict, format: str = 'JSON') -> bytes:
        """Export market summary report"""
        report_data = {
            'export_timestamp': datetime.now().isoformat(),
            'summary_statistics': summary_stats,
            'market_data': {
                'total_offers': len(market_data),
                'platforms': market_data['platform'].unique().tolist() if not market_data.empty else [],
                'cryptocurrencies': market_data['crypto'].unique().tolist() if not market_data.empty else [],
                'price_ranges': self._calculate_price_ranges(market_data)
            }
        }

        if format.upper() == 'JSON':
            return self._export_to_json(report_data)
        elif format.upper() == 'CSV':
            # Flatten the report for CSV export
            flattened_data = self._flatten_report_for_csv(report_data)
            return self._export_to_csv(flattened_data)
        else:
            raise ValueError(f"Unsupported export format for market summary: {format}")

    def export_alerts_log(self, alerts: List[Dict], format: str = 'CSV') -> bytes:
        """Export alerts log data"""
        if not alerts:
            raise ValueError("No alerts to export")

        # Convert alerts to DataFrame
        alerts_df = pd.DataFrame(alerts)
        
        # Flatten nested data
        export_data = []
        for _, alert in alerts_df.iterrows():
            flat_alert = {
                'timestamp': alert['timestamp'],
                'crypto': alert['crypto'],
                'alert_type': alert['alert_type'],
                'urgency': alert.get('urgency', 'LOW'),
                'spread_percentage': alert['spread_percentage'],
                'profit_potential': alert['profit_potential'],
                'roi_percentage': alert['roi_percentage'],
                'buy_from_platform': alert['buy_from']['platform'],
                'buy_from_merchant': alert['buy_from']['merchant'],
                'buy_from_price': alert['buy_from']['price'],
                'sell_to_platform': alert['sell_to']['platform'],
                'sell_to_merchant': alert['sell_to']['merchant'],
                'sell_to_price': alert['sell_to']['price'],
                'max_amount': alert['max_amount']
            }
            export_data.append(flat_alert)

        export_df = pd.DataFrame(export_data)

        if format.upper() == 'CSV':
            return self._export_to_csv(export_df)
        elif format.upper() == 'JSON':
            return self._export_to_json(export_data)
        elif format.upper() == 'EXCEL':
            return self._export_to_excel(export_df)
        else:
            raise ValueError(f"Unsupported export format: {format}")

    def _prepare_spreads_for_export(self, spreads_df: pd.DataFrame) -> pd.DataFrame:
        """Prepare spreads data for export with readable formatting"""
        export_df = spreads_df.copy()
        
        # Format columns for better readability
        if 'buy_from_price' in export_df.columns:
            export_df['buy_from_price_formatted'] = export_df['buy_from_price'].apply(format_currency)
        if 'sell_to_price' in export_df.columns:
            export_df['sell_to_price_formatted'] = export_df['sell_to_price'].apply(format_currency)
        if 'profit_potential' in export_df.columns:
            export_df['profit_potential_formatted'] = export_df['profit_potential'].apply(format_currency)
        if 'timestamp' in export_df.columns:
            export_df['timestamp_formatted'] = export_df['timestamp'].dt.strftime('%Y-%m-%d %H:%M:%S')

        # Select and order columns for export
        export_columns = [
            'timestamp_formatted', 'crypto', 'spread_percentage', 'profit_potential_formatted',
            'roi_percentage', 'buy_from_platform', 'buy_from_merchant', 'buy_from_price_formatted',
            'sell_to_platform', 'sell_to_merchant', 'sell_to_price_formatted', 'max_arbitrage_amount'
        ]
        
        # Only include columns that exist
        available_columns = [col for col in export_columns if col in export_df.columns]
        
        return export_df[available_columns]

    def _prepare_historical_for_export(self, historical_df: pd.DataFrame) -> pd.DataFrame:
        """Prepare historical data for export"""
        export_df = historical_df.copy()
        
        # Sort by timestamp
        if 'timestamp' in export_df.columns:
            export_df = export_df.sort_values('timestamp', ascending=False)
            export_df['timestamp_formatted'] = export_df['timestamp'].dt.strftime('%Y-%m-%d %H:%M:%S')

        return export_df

    def _calculate_price_ranges(self, market_data: pd.DataFrame) -> Dict:
        """Calculate price ranges for market summary"""
        if market_data.empty:
            return {}

        price_ranges = {}
        for crypto in market_data['crypto'].unique():
            crypto_data = market_data[market_data['crypto'] == crypto]
            price_ranges[crypto] = {
                'min_price': crypto_data['price'].min(),
                'max_price': crypto_data['price'].max(),
                'avg_price': crypto_data['price'].mean(),
                'median_price': crypto_data['price'].median(),
                'price_std': crypto_data['price'].std()
            }
        
        return price_ranges

    def _flatten_report_for_csv(self, report_data: Dict) -> List[Dict]:
        """Flatten complex report data for CSV export"""
        flattened = []
        
        # Add summary statistics
        summary = report_data.get('summary_statistics', {})
        for key, value in summary.items():
            flattened.append({
                'category': 'summary',
                'metric': key,
                'value': str(value),
                'timestamp': report_data['export_timestamp']
            })
        
        # Add market data
        market = report_data.get('market_data', {})
        for key, value in market.items():
            if key != 'price_ranges':
                flattened.append({
                    'category': 'market',
                    'metric': key,
                    'value': str(value),
                    'timestamp': report_data['export_timestamp']
                })
        
        # Add price ranges
        price_ranges = market.get('price_ranges', {})
        for crypto, ranges in price_ranges.items():
            for metric, value in ranges.items():
                flattened.append({
                    'category': 'price_range',
                    'crypto': crypto,
                    'metric': metric,
                    'value': str(value),
                    'timestamp': report_data['export_timestamp']
                })
        
        return flattened

    def _export_to_csv(self, data) -> bytes:
        """Export data to CSV format"""
        output = StringIO()
        
        if isinstance(data, pd.DataFrame):
            data.to_csv(output, index=False)
        else:
            # Assume it's a list of dictionaries
            if data:
                writer = csv.DictWriter(output, fieldnames=data[0].keys())
                writer.writeheader()
                writer.writerows(data)
        
        output.seek(0)
        return output.getvalue().encode('utf-8')

    def _export_to_json(self, data) -> bytes:
        """Export data to JSON format"""
        if isinstance(data, pd.DataFrame):
            # Convert DataFrame to list of dictionaries
            json_data = data.to_dict('records')
        else:
            json_data = data
        
        # Custom JSON encoder for datetime and other types
        def json_serializer(obj):
            if isinstance(obj, pd.Timestamp):
                return obj.isoformat()
            elif isinstance(obj, datetime):
                return obj.isoformat()
            elif pd.isna(obj):
                return None
            else:
                return str(obj)
        
        json_string = json.dumps(json_data, default=json_serializer, indent=2)
        return json_string.encode('utf-8')

    def _export_to_excel(self, data) -> bytes:
        """Export data to Excel format"""
        output = BytesIO()
        
        if isinstance(data, pd.DataFrame):
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                data.to_excel(writer, sheet_name='Data', index=False)
        else:
            # Convert to DataFrame first
            df = pd.DataFrame(data)
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='Data', index=False)
        
        output.seek(0)
        return output.getvalue()

    def generate_filename(self, data_type: str, format: str) -> str:
        """Generate a filename for the export"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        extension = format.lower()
        if extension == 'excel':
            extension = 'xlsx'
        
        return f"crypto_p2p_{data_type}_{timestamp}.{extension}"

if __name__ == "__main__":
    # Test the export manager
    export_manager = ExportManager()
    
    # Create sample data
    sample_spreads = pd.DataFrame([
        {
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
            'max_arbitrage_amount': 1000,
            'timestamp': datetime.now()
        }
    ])
    
    # Test CSV export
    try:
        csv_data = export_manager.export_spreads_data(sample_spreads, 'CSV')
        print(f"CSV export successful: {len(csv_data)} bytes")
        
        json_data = export_manager.export_spreads_data(sample_spreads, 'JSON')
        print(f"JSON export successful: {len(json_data)} bytes")
        
    except Exception as e:
        print(f"Export test failed: {e}")
