"""
Enhanced Streamlit dashboard for P2P market monitoring with improved features
"""

import streamlit as st
import pandas as pd
import time
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import threading
from typing import Optional, List
import logging

from scraper import P2PScraper
from data_processor import P2PDataProcessor
from alert_system import AlertSystem, streamlit_alert_callback
from export_manager import ExportManager
from config import MONITORING_INTERVAL, CRYPTO_CURRENCIES, FIAT_CURRENCY
from utils import format_currency, format_percentage, format_timestamp

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Page configuration
st.set_page_config(
    page_title="Enhanced P2P Crypto Arbitrage Monitor",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .alert-success {
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        color: #155724;
        padding: 0.75rem;
        border-radius: 0.25rem;
    }
    .alert-warning {
        background-color: #fff3cd;
        border: 1px solid #ffeaa7;
        color: #856404;
        padding: 0.75rem;
        border-radius: 0.25rem;
    }
    .alert-danger {
        background-color: #f8d7da;
        border: 1px solid #f5c6cb;
        color: #721c24;
        padding: 0.75rem;
        border-radius: 0.25rem;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
def initialize_session_state():
    """Initialize all session state variables"""
    defaults = {
        'scraper': P2PScraper(),
        'processor': P2PDataProcessor(),
        'alert_system': AlertSystem(),
        'export_manager': ExportManager(),
        'last_update': None,
        'current_data': pd.DataFrame(),
        'spreads_data': pd.DataFrame(),
        'auto_refresh': True,
        'alert_enabled': True,
        'export_history': [],
        'market_summary': {},
        'recent_alerts': []
    }
    
    for key, default_value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = default_value

initialize_session_state()

# Setup alert callback
if st.session_state.alert_enabled:
    st.session_state.alert_system.add_callback(streamlit_alert_callback)

def fetch_market_data() -> bool:
    """Fetch new market data with improved error handling"""
    try:
        with st.spinner("🔄 Fetching market data from multiple P2P platforms..."):
            # Get raw offers data
            raw_data = st.session_state.scraper.get_market_data()

            if not raw_data.empty:
                # Add to historical data
                st.session_state.processor.add_data(raw_data)

                # Calculate spreads with corrected arbitrage logic
                spreads = st.session_state.processor.calculate_spreads(raw_data)

                # Get market summary
                market_summary = st.session_state.processor.get_market_summary(raw_data)

                # Check for alerts
                if st.session_state.alert_enabled and not spreads.empty:
                    new_alerts = st.session_state.alert_system.check_opportunities(spreads)
                    if new_alerts:
                        st.session_state.recent_alerts.extend(new_alerts)

                # Update session state
                st.session_state.current_data = raw_data
                st.session_state.spreads_data = spreads
                st.session_state.market_summary = market_summary
                st.session_state.last_update = datetime.now()

                logger.info(f"Data update successful: {len(raw_data)} offers, {len(spreads)} spreads")
                return True
            else:
                st.warning("⚠️ No data retrieved from P2P platforms. Check your internet connection.")
                return False

    except Exception as e:
        st.error(f"❌ Error fetching data: {str(e)}")
        logger.error(f"Error in fetch_market_data: {e}")
        return False

def render_sidebar():
    """Render the sidebar with controls and filters"""
    st.sidebar.header("🎛️ Control Panel")

    # Manual refresh button
    if st.sidebar.button("🔄 Refresh Data", type="primary", use_container_width=True):
        if fetch_market_data():
            st.success("✅ Data refreshed successfully!")
            st.rerun()

    # Auto refresh toggle
    auto_refresh = st.sidebar.checkbox(
        "🔄 Auto Refresh", 
        value=st.session_state.auto_refresh,
        help=f"Automatically refresh data every {MONITORING_INTERVAL} seconds"
    )
    st.session_state.auto_refresh = auto_refresh

    # Alert system toggle
    alert_enabled = st.sidebar.checkbox(
        "🚨 Enable Alerts", 
        value=st.session_state.alert_enabled,
        help="Enable notifications for high-profit opportunities"
    )
    st.session_state.alert_enabled = alert_enabled

    st.sidebar.divider()

    # Filters section
    st.sidebar.header("🔍 Filters")
    
    # Spread filters
    min_spread = st.sidebar.slider(
        "Minimum Spread %", 
        0.0, 10.0, 0.5, 0.1,
        help="Filter opportunities by minimum spread percentage"
    )
    
    min_profit = st.sidebar.number_input(
        f"Minimum Profit ({FIAT_CURRENCY})", 
        value=5.0, step=1.0, min_value=0.0,
        help="Filter opportunities by minimum profit amount"
    )
    
    # Amount filters
    min_amount = st.sidebar.number_input(
        "Minimum Available Amount", 
        value=100, step=50, min_value=0,
        help="Filter by minimum available amount for arbitrage"
    )
    
    # Completion rate filter
    min_completion_rate = st.sidebar.slider(
        "Minimum Completion Rate %", 
        0, 100, 80,
        help="Filter merchants by minimum completion rate"
    )
    
    # Cryptocurrency selection
    selected_cryptos = st.sidebar.multiselect(
        "Select Cryptocurrencies",
        CRYPTO_CURRENCIES,
        default=CRYPTO_CURRENCIES,
        help="Choose which cryptocurrencies to monitor"
    )

    # Alert thresholds
    if st.session_state.alert_enabled:
        st.sidebar.header("🚨 Alert Settings")
        
        alert_spread = st.sidebar.slider(
            "Alert Spread Threshold %", 
            0.5, 10.0, 2.0, 0.1
        )
        
        alert_profit = st.sidebar.number_input(
            f"Alert Profit Threshold ({FIAT_CURRENCY})", 
            value=10.0, step=1.0, min_value=0.0
        )
        
        # Update alert thresholds
        st.session_state.alert_system.set_thresholds(
            min_spread_percentage=alert_spread,
            min_profit_amount=alert_profit
        )

    return {
        'min_spread': min_spread,
        'min_profit': min_profit,
        'min_amount': min_amount,
        'min_completion_rate': min_completion_rate,
        'selected_cryptos': selected_cryptos
    }

def render_header():
    """Render the main header with status information"""
    st.title("💰 Enhanced P2P Crypto Arbitrage Monitor")
    st.markdown(f"**Real-time monitoring of arbitrage opportunities across multiple P2P platforms with {FIAT_CURRENCY}**")

    # Status metrics
    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        if st.session_state.last_update:
            time_ago = format_timestamp(st.session_state.last_update)
            st.metric(
                "Last Update",
                time_ago,
                delta=f"Updated {time_ago}"
            )
        else:
            st.metric("Last Update", "Never", delta="Click Refresh")

    with col2:
        offers_count = len(st.session_state.current_data) if not st.session_state.current_data.empty else 0
        st.metric("Total Offers", f"{offers_count:,}")

    with col3:
        spreads_count = len(st.session_state.spreads_data) if not st.session_state.spreads_data.empty else 0
        st.metric("Arbitrage Opportunities", spreads_count)

    with col4:
        platforms = st.session_state.current_data['platform'].nunique() if not st.session_state.current_data.empty else 0
        st.metric("Active Platforms", platforms)

    with col5:
        alert_count = len(st.session_state.recent_alerts)
        if alert_count > 0:
            st.metric("Recent Alerts", alert_count, delta="🚨")
        else:
            st.metric("Recent Alerts", "0")

def render_top_opportunity(filtered_spreads: pd.DataFrame):
    """Render the top arbitrage opportunity highlight"""
    if filtered_spreads.empty:
        return

    st.subheader("🎯 Best Arbitrage Opportunity")
    
    top_opportunity = filtered_spreads.iloc[0]
    
    # Create columns for the opportunity details
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.markdown("**💱 Cryptocurrency**")
        st.markdown(f"# {top_opportunity['crypto']}")
        st.markdown(f"**Spread:** {format_percentage(top_opportunity['spread_percentage'])}")

    with col2:
        st.markdown("**📉 Buy From (Lowest Price)**")
        st.markdown(f"**Price:** {format_currency(top_opportunity['buy_from_price'])}")
        st.markdown(f"**Platform:** {top_opportunity['buy_from_platform']}")
        st.markdown(f"**Merchant:** {top_opportunity['buy_from_merchant']}")
        st.markdown(f"**Available:** {top_opportunity['buy_available']:.0f}")

    with col3:
        st.markdown("**📈 Sell To (Highest Price)**")
        st.markdown(f"**Price:** {format_currency(top_opportunity['sell_to_price'])}")
        st.markdown(f"**Platform:** {top_opportunity['sell_to_platform']}")
        st.markdown(f"**Merchant:** {top_opportunity['sell_to_merchant']}")
        st.markdown(f"**Available:** {top_opportunity['sell_available']:.0f}")

    with col4:
        st.markdown("**💰 Profit Analysis**")
        st.markdown(f"**Profit:** {format_currency(top_opportunity['profit_potential'])}")
        st.markdown(f"**ROI:** {top_opportunity['roi_percentage']:.2f}%")
        st.markdown(f"**Max Amount:** {top_opportunity['max_arbitrage_amount']:.0f}")

    # Action buttons
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔗 Open Buy Link", key="buy_link"):
            st.markdown(f"[Open in new tab]({top_opportunity['buy_from_link']})")
    
    with col2:
        if st.button("🔗 Open Sell Link", key="sell_link"):
            st.markdown(f"[Open in new tab]({top_opportunity['sell_to_link']})")

def render_opportunities_table(filtered_spreads: pd.DataFrame):
    """Render the arbitrage opportunities table"""
    st.subheader("📊 All Arbitrage Opportunities")

    if filtered_spreads.empty:
        st.info("📭 No arbitrage opportunities found matching your criteria. Try adjusting the filters.")
        return

    # Prepare display data
    display_data = filtered_spreads.copy()
    
    # Format columns for display
    display_data['Buy From Price'] = display_data['buy_from_price'].apply(format_currency)
    display_data['Sell To Price'] = display_data['sell_to_price'].apply(format_currency)
    display_data['Spread %'] = display_data['spread_percentage'].apply(lambda x: f"{x:.2f}%")
    display_data['Profit'] = display_data['profit_potential'].apply(format_currency)
    display_data['ROI %'] = display_data['roi_percentage'].apply(lambda x: f"{x:.2f}%")
    
    # Select columns for display
    display_columns = [
        'crypto', 'Spread %', 'Profit', 'ROI %',
        'Buy From Price', 'buy_from_platform', 'buy_from_merchant',
        'Sell To Price', 'sell_to_platform', 'sell_to_merchant',
        'max_arbitrage_amount'
    ]
    
    # Rename columns
    column_names = {
        'crypto': 'Crypto',
        'buy_from_platform': 'Buy Platform',
        'buy_from_merchant': 'Buy Merchant',
        'sell_to_platform': 'Sell Platform', 
        'sell_to_merchant': 'Sell Merchant',
        'max_arbitrage_amount': 'Max Amount'
    }
    
    display_df = pd.DataFrame(display_data[display_columns]).rename(columns=column_names)
    
    # Display with formatting
    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True
    )

def render_charts(filtered_spreads: pd.DataFrame):
    """Render various charts for data visualization"""
    if filtered_spreads.empty:
        return

    st.subheader("📈 Market Analysis")

    # Create tabs for different chart types
    tab1, tab2, tab3, tab4 = st.tabs(["📊 Spread Analysis", "💱 Platform Comparison", "📈 Historical Trends", "🎯 Opportunity Heatmap"])

    with tab1:
        col1, col2 = st.columns(2)
        
        with col1:
            # Spread distribution
            fig_spread = px.histogram(
                filtered_spreads,
                x='spread_percentage',
                nbins=20,
                title='Spread Distribution',
                labels={'spread_percentage': 'Spread %', 'count': 'Number of Opportunities'}
            )
            fig_spread.update_layout(showlegend=False)
            st.plotly_chart(fig_spread, use_container_width=True)
        
        with col2:
            # ROI vs Spread scatter
            fig_scatter = px.scatter(
                filtered_spreads,
                x='spread_percentage',
                y='roi_percentage',
                size='profit_potential',
                color='crypto',
                title='ROI vs Spread Analysis',
                labels={'spread_percentage': 'Spread %', 'roi_percentage': 'ROI %'}
            )
            st.plotly_chart(fig_scatter, use_container_width=True)

    with tab2:
        # Platform comparison
        if len(filtered_spreads) > 0:
            platform_stats = []
            for platform in filtered_spreads['buy_from_platform'].unique():
                platform_data = filtered_spreads[
                    (filtered_spreads['buy_from_platform'] == platform) |
                    (filtered_spreads['sell_to_platform'] == platform)
                ]
                if not platform_data.empty:
                    platform_stats.append({
                        'Platform': platform,
                        'Opportunities': len(platform_data),
                        'Avg Spread %': platform_data['spread_percentage'].mean(),
                        'Max Spread %': platform_data['spread_percentage'].max(),
                        'Total Profit Potential': platform_data['profit_potential'].sum()
                    })
            
            if platform_stats:
                platform_df = pd.DataFrame(platform_stats)
                
                col1, col2 = st.columns(2)
                
                with col1:
                    fig_platform = px.bar(
                        platform_df,
                        x='Platform',
                        y='Opportunities',
                        title='Opportunities by Platform'
                    )
                    st.plotly_chart(fig_platform, use_container_width=True)
                
                with col2:
                    fig_profit = px.bar(
                        platform_df,
                        x='Platform',
                        y='Total Profit Potential',
                        title='Total Profit Potential by Platform'
                    )
                    st.plotly_chart(fig_profit, use_container_width=True)
                
                st.dataframe(platform_df, use_container_width=True, hide_index=True)

    with tab3:
        # Historical trends
        historical_data = st.session_state.processor.get_historical_spreads()
        if not historical_data.empty and len(historical_data) > 1:
            # Filter last 24 hours
            recent_history = st.session_state.processor.get_spread_trends(hours=24)
            
            if not recent_history.empty:
                fig_history = px.line(
                    recent_history,
                    x='timestamp',
                    y='spread_percentage',
                    color='crypto',
                    title='Spread Evolution (Last 24 Hours)',
                    markers=True
                )
                fig_history.update_layout(
                    xaxis_title="Time",
                    yaxis_title="Spread %",
                    hovermode='x unified'
                )
                st.plotly_chart(fig_history, use_container_width=True)
                
                # Show trend statistics
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Avg Spread (24h)", f"{recent_history['spread_percentage'].mean():.2f}%")
                with col2:
                    st.metric("Max Spread (24h)", f"{recent_history['spread_percentage'].max():.2f}%")
                with col3:
                    st.metric("Total Opportunities (24h)", len(recent_history))
            else:
                st.info("📊 Not enough historical data yet. Check back after a few data updates.")
        else:
            st.info("📊 Historical data is being collected. Check back after a few data updates.")

    with tab4:
        # Opportunity heatmap
        if len(filtered_spreads) > 1:
            # Create a matrix of buy platforms vs sell platforms
            heatmap_data = filtered_spreads.groupby(['buy_from_platform', 'sell_to_platform']).agg({
                'spread_percentage': 'mean',
                'profit_potential': 'sum'
            }).reset_index()
            
            if not heatmap_data.empty:
                fig_heatmap = px.density_heatmap(
                    heatmap_data,
                    x='buy_from_platform',
                    y='sell_to_platform',
                    z='spread_percentage',
                    title='Average Spread by Platform Pair',
                    labels={'z': 'Avg Spread %'}
                )
                st.plotly_chart(fig_heatmap, use_container_width=True)

def render_alerts_section():
    """Render the alerts section"""
    if not st.session_state.alert_enabled:
        return

    st.subheader("🚨 Alert System")

    # Get recent alerts
    recent_alerts = st.session_state.alert_system.get_recent_alerts(hours=24)
    
    if recent_alerts:
        st.markdown(f"**{len(recent_alerts)} alerts in the last 24 hours**")
        
        # Show alert statistics
        alert_stats = st.session_state.alert_system.get_alert_statistics()
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Alerts", alert_stats['total_alerts'])
        with col2:
            st.metric("Last 24h", alert_stats['alerts_last_24h'])
        with col3:
            st.metric("Avg Profit", format_currency(alert_stats['avg_profit_potential']))
        with col4:
            st.metric("Top Crypto", alert_stats['top_crypto'] or "N/A")
        
        # Show recent alerts
        with st.expander("Recent Alert History", expanded=False):
            for alert in recent_alerts[:10]:  # Show last 10 alerts
                urgency_color = {
                    'CRITICAL': '🔴',
                    'HIGH': '🟠',
                    'MEDIUM': '🟡',
                    'LOW': '🟢'
                }.get(alert.get('urgency', 'LOW'), '⚪')
                
                st.markdown(
                    f"{urgency_color} **{alert['crypto']}** - "
                    f"{alert['spread_percentage']:.2f}% spread - "
                    f"{format_currency(alert['profit_potential'])} profit - "
                    f"*{alert['timestamp'][:19]}*"
                )
    else:
        st.info("🔕 No recent alerts. The system is monitoring for opportunities...")

def render_export_section():
    """Render the data export section"""
    st.subheader("📥 Export Data")

    if st.session_state.spreads_data.empty:
        st.info("📭 No data available to export. Fetch some market data first.")
        return

    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("📊 Export Current Opportunities", use_container_width=True):
            try:
                csv_data = st.session_state.export_manager.export_spreads_data(
                    st.session_state.spreads_data, 'CSV'
                )
                filename = st.session_state.export_manager.generate_filename('opportunities', 'CSV')
                st.download_button(
                    label="💾 Download CSV",
                    data=csv_data,
                    file_name=filename,
                    mime="text/csv"
                )
                st.success("✅ Export prepared!")
            except Exception as e:
                st.error(f"❌ Export failed: {e}")

    with col2:
        historical_data = st.session_state.processor.get_historical_spreads()
        if not historical_data.empty:
            if st.button("📈 Export Historical Data", use_container_width=True):
                try:
                    csv_data = st.session_state.export_manager.export_historical_data(
                        historical_data, 'CSV'
                    )
                    filename = st.session_state.export_manager.generate_filename('historical', 'CSV')
                    st.download_button(
                        label="💾 Download Historical CSV",
                        data=csv_data,
                        file_name=filename,
                        mime="text/csv"
                    )
                    st.success("✅ Historical export prepared!")
                except Exception as e:
                    st.error(f"❌ Export failed: {e}")
        else:
            st.button("📈 Export Historical Data", disabled=True, use_container_width=True)
            st.caption("No historical data available")

    with col3:
        if st.session_state.recent_alerts:
            if st.button("🚨 Export Alerts Log", use_container_width=True):
                try:
                    csv_data = st.session_state.export_manager.export_alerts_log(
                        st.session_state.alert_system.get_recent_alerts(hours=168), 'CSV'  # Last week
                    )
                    filename = st.session_state.export_manager.generate_filename('alerts', 'CSV')
                    st.download_button(
                        label="💾 Download Alerts CSV",
                        data=csv_data,
                        file_name=filename,
                        mime="text/csv"
                    )
                    st.success("✅ Alerts export prepared!")
                except Exception as e:
                    st.error(f"❌ Export failed: {e}")
        else:
            st.button("🚨 Export Alerts Log", disabled=True, use_container_width=True)
            st.caption("No alerts available")

def main():
    """Main application function"""
    # Render sidebar and get filters
    filters = render_sidebar()
    
    # Render header
    render_header()

    # Check for initial data load
    if st.session_state.spreads_data.empty:
        st.info("👋 Welcome! Click 'Refresh Data' to start monitoring P2P arbitrage opportunities.")
        
        col1, col2, col3 = st.columns([1, 1, 1])
        with col2:
            if st.button("🚀 Start Monitoring", type="primary", use_container_width=True):
                if fetch_market_data():
                    st.success("✅ Monitoring started! Data loaded successfully.")
                    st.rerun()
                else:
                    st.error("❌ Failed to load initial data. Please check your connection.")
        return

    # Filter spreads based on sidebar criteria
    filtered_spreads = st.session_state.processor.get_arbitrage_opportunities(
        st.session_state.spreads_data,
        min_spread_percentage=filters['min_spread']
    )
    
    # Apply additional filters
    if filters['selected_cryptos']:
        filtered_spreads = filtered_spreads[filtered_spreads['crypto'].isin(filters['selected_cryptos'])]
    
    if filters['min_profit'] > 0:
        filtered_spreads = filtered_spreads[filtered_spreads['profit_potential'] >= filters['min_profit']]

    # Main content sections
    if not filtered_spreads.empty:
        render_top_opportunity(filtered_spreads)
        st.divider()
        
        render_opportunities_table(filtered_spreads)
        st.divider()
        
        render_charts(filtered_spreads)
        st.divider()
    else:
        st.warning("⚠️ No arbitrage opportunities found matching your criteria. Try adjusting the filters in the sidebar.")
        
        # Show all available data for reference
        if not st.session_state.spreads_data.empty:
            with st.expander("📊 View All Available Opportunities"):
                st.dataframe(st.session_state.spreads_data, use_container_width=True)

    # Alerts section
    render_alerts_section()
    st.divider()
    
    # Export section
    render_export_section()

    # Auto refresh mechanism
    if st.session_state.auto_refresh and st.session_state.last_update:
        time_since_update = (datetime.now() - st.session_state.last_update).total_seconds()
        
        if time_since_update >= MONITORING_INTERVAL:
            with st.spinner("🔄 Auto-refreshing data..."):
                if fetch_market_data():
                    st.rerun()
        else:
            # Show countdown in sidebar
            remaining = int(MONITORING_INTERVAL - time_since_update)
            st.sidebar.info(f"⏱️ Next auto-refresh in: {remaining}s")
            
            # Sleep briefly then rerun to update countdown
            time.sleep(1)
            st.rerun()

    # Footer
    st.markdown("---")
    st.markdown(
        "💡 **Pro Tip:** Enable auto-refresh and alerts to never miss profitable arbitrage opportunities! "
        "This tool monitors multiple P2P platforms simultaneously for the best spreads."
    )

if __name__ == "__main__":
    main()
