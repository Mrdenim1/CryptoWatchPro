# Overview

This is a P2P cryptocurrency arbitrage monitoring system built with Python and Streamlit. The application scrapes peer-to-peer cryptocurrency trading platforms (primarily Binance P2P, with plans for OKX, KuCoin, and Bybit) to identify profitable arbitrage opportunities by analyzing price spreads between different merchants. It features real-time monitoring, automated alerts for high-profit opportunities, historical data tracking, and data export capabilities.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Frontend Architecture
- **Framework**: Streamlit web application with interactive dashboard
- **Visualization**: Plotly for charts and graphs displaying price spreads and profit opportunities
- **Styling**: Custom CSS for enhanced UI/UX with metric cards and color-coded alerts
- **Layout**: Wide layout with expandable sidebar for configuration options

## Backend Architecture
- **Scraping Engine**: Multi-threaded web scraper using requests and concurrent.futures
- **Data Processing**: Pandas-based data processor for calculating spreads, profits, and ROI
- **Alert System**: Event-driven alert system with configurable thresholds and callback functions
- **Export System**: Multi-format data export supporting CSV, JSON, and Excel formats

## Data Storage
- **Historical Data**: JSON file-based storage for price spreads and arbitrage opportunities
- **Alert Logs**: JSON file storage for alert history and notifications
- **Configuration**: Python configuration files for platform settings and thresholds

## Key Design Patterns
- **Modular Architecture**: Separated concerns with distinct modules for scraping, processing, alerts, and exports
- **Rate Limiting**: Built-in rate limiting to prevent platform blocking
- **Error Handling**: Comprehensive error handling with logging throughout all modules
- **Concurrent Processing**: Multi-platform data scraping using thread pools for efficiency

## Authentication & Security
- **User Agent Rotation**: Random user agent selection to avoid detection
- **Request Headers**: Randomized headers to mimic legitimate browser requests
- **Rate Limiting**: Platform-specific rate limiting to respect API limits

# External Dependencies

## Third-Party Libraries
- **streamlit**: Web application framework for dashboard interface
- **pandas**: Data manipulation and analysis library
- **plotly**: Interactive visualization library for charts and graphs  
- **requests**: HTTP library for web scraping and API calls
- **numpy**: Numerical computing library for calculations

## Web Services
- **Binance P2P API**: Primary data source for cryptocurrency P2P trading data
- **OKX P2P API**: Secondary platform (planned implementation)
- **KuCoin P2P API**: Secondary platform (planned implementation)  
- **Bybit P2P API**: Secondary platform (planned implementation)

## File System Dependencies
- **alerts_log.json**: Persistent storage for alert history
- **historical_data.json**: Historical price spread and arbitrage data
- **Export files**: Generated CSV, JSON, and Excel files for data export

## Configuration
- **Platform URLs**: Configured API endpoints for each P2P platform
- **Rate Limits**: Platform-specific request throttling settings
- **Alert Thresholds**: Configurable profit and spread percentage thresholds
- **Currency Settings**: Support for multiple fiat and cryptocurrency pairs