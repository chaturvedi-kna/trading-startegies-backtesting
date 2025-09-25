import pandas as pd
import numpy as np
import requests
import json
from datetime import datetime, timedelta
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import warnings
warnings.filterwarnings('ignore')
import base64
warnings.filterwarnings('ignore')

@dataclass
class Position:
    """Class to track position details"""
    entry_price: float
    entry_time: datetime
    position_type: str  # 'long' or 'short'
    lots: int
    stop_loss: float
    entry_candle_index: int
    position_label: str  # 'base' or 'add'
    breakout_candle_low: float = None
    breakout_candle_high: float = None

@dataclass
class Trade:
    """Class to store completed trade details"""
    symbol: str
    entry_time: datetime
    exit_time: datetime
    entry_price: float
    exit_price: float
    position_type: str
    lots: int
    pnl: float
    exit_reason: str
    labels: List[str]


class MStockAPI:
    """Enhanced MStock API wrapper with better error handling and debugging"""
    
    def __init__(self, api_key: str, jwt_token: str, debug: bool = True):
        self.api_key = api_key
        self.jwt_token = jwt_token
        self.debug = debug
        self.base_url = "https://api.mstock.trade/openapi/typeb"
        self.session = requests.Session()
        
        # Set headers
        self.session.headers.update({
            'X-Mirae-Version': '1',
            'Authorization': f'Bearer {jwt_token}',
            'X-PrivateKey': api_key,
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        })
        
        # Symbol token mapping for indices
        self.symbol_tokens = {
            'NIFTY': '10000999',      # Nifty 50
            'BANKNIFTY': '10000888',  # Bank Nifty
            'SENSEX': '100002222',    # Sensex
            'MIDCPNIFTY': '100003333' # Midcap Nifty
        }
        
        self.exchange = "NSE"  # Default exchange
        
        if self.debug:
            self.debug_token_info()
    
    def debug_token_info(self):
        """Debug JWT token information"""
        try:
            # Decode JWT token (without verification for debugging)
            parts = self.jwt_token.split('.')
            if len(parts) >= 2:
                # Decode payload (add padding if needed)
                payload = parts[1]
                # Add padding if needed
                payload += '=' * (4 - len(payload) % 4)
                decoded = base64.b64decode(payload)
                token_data = json.loads(decoded)
                
                print("🔍 JWT Token Info:")
                print(f"  Username: {token_data.get('USERNAME', 'N/A')}")
                print(f"  API Type: {token_data.get('APITYPE', 'N/A')}")
                print(f"  Issued At: {datetime.fromtimestamp(token_data.get('iat', 0))}")
                print(f"  Expires At: {datetime.fromtimestamp(token_data.get('exp', 0))}")
                print(f"  Current Time: {datetime.now()}")
                
                # Check if token is expired
                exp_time = datetime.fromtimestamp(token_data.get('exp', 0))
                if datetime.now() > exp_time:
                    print("❌ TOKEN IS EXPIRED! Please generate a new one.")
                else:
                    print("✅ Token is still valid.")
                    
        except Exception as e:
            print(f"Could not decode token: {e}")
    
    def get_historical_data(self, symbol: str, from_date: str, to_date: str, interval: str = "ONE_MINUTE") -> pd.DataFrame:
        """
        Fetch historical data from MStock API
        
        Parameters:
        symbol: Trading symbol (e.g., "NIFTY", "BANKNIFTY", "SENSEX", "MIDCPNIFTY")
        from_date: Start date (YYYY-MM-DD HH:MM) e.g., "2024-08-02 09:15"
        to_date: End date (YYYY-MM-DD HH:MM) e.g., "2024-08-04 15:30"
        interval: Time interval ("ONE_MINUTE", "THREE_MINUTE", "FIVE_MINUTE", etc.)
        """
        endpoint = f"{self.base_url}/instruments/historical"
        
        # Get symbol token
        if symbol not in self.symbol_tokens:
            print(f"Symbol {symbol} not found in symbol tokens mapping")
            return pd.DataFrame()
        
        symbol_token = self.symbol_tokens[symbol]
        
        # Prepare request payload
        payload = {
            "exchange": self.exchange,
            "symboltoken": symbol_token,
            "interval": interval,
            "fromdate": from_date,
            "todate": to_date
        }
        
        try:
            response = self.session.post(endpoint, json=payload)
            response.raise_for_status()
            
            data = response.json()
            
            # Check response status
            if data.get('status') == 'false':
                print(f"API Error for {symbol}: {data.get('message', 'Unknown error')}")
                return pd.DataFrame()
            
            # Convert to DataFrame
            if 'data' in data and 'candles' in data['data'] and data['data']['candles']:
                candles = data['data']['candles']
                
                # Create DataFrame from candles array
                # Format: [timestamp, open, high, low, close, volume]
                df = pd.DataFrame(candles, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                
                # Convert timestamp to datetime
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                df.set_index('timestamp', inplace=True)
                df = df.sort_index()
                
                # Convert price columns to float
                price_columns = ['open', 'high', 'low', 'close']
                for col in price_columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce')
                
                # Convert volume to int
                df['volume'] = pd.to_numeric(df['volume'], errors='coerce').fillna(0).astype(int)
                
                print(f"Fetched {len(df)} candles for {symbol}")
                return df
            else:
                print(f"No candle data returned for {symbol}")
                return pd.DataFrame()
                
        except requests.exceptions.RequestException as e:
            print(f"API request failed for {symbol}: {e}")
            return pd.DataFrame()
        except Exception as e:
            print(f"Error processing data for {symbol}: {e}")
            return pd.DataFrame()
    
    def get_option_chain(self, symbol: str, expiry_date: str) -> dict:
        """Get option chain data for ATM calculations"""
        endpoint = f"{self.base_url}/option-chain"
        
        # Get symbol token
        if symbol not in self.symbol_tokens:
            print(f"Symbol {symbol} not found for option chain")
            return {}
        
        symbol_token = self.symbol_tokens[symbol]
        
        payload = {
            'exchange': self.exchange,
            'symboltoken': symbol_token,
            'expiry': expiry_date
        }
        
        try:
            response = self.session.get(endpoint, json=payload)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('status') == 'false':
                print(f"Option chain API Error for {symbol}: {data.get('message', 'Unknown error')}")
                return {}
            
            return data.get('data', {})
        except Exception as e:
            print(f"Error fetching option chain for {symbol}: {e}")
            return {}
    
    def add_custom_symbol(self, symbol_name: str, symbol_token: str, exchange: str = "NSE"):
        """Add custom symbol token mapping"""
        self.symbol_tokens[symbol_name] = symbol_token
        print(f"Added custom symbol: {symbol_name} -> {symbol_token}")
    
    def list_available_symbols(self):
        """List all available symbols and their tokens"""
        print("Available Symbols:")
        for symbol, token in self.symbol_tokens.items():
            print(f"  {symbol}: {token}")
    
    def format_datetime_for_api(self, date_str: str, time_str: str = "09:15") -> str:
        """
        Format datetime for API request
        
        Parameters:
        date_str: Date in YYYY-MM-DD format
        time_str: Time in HH:MM format (default: "09:15")
        
        Returns:
        Formatted datetime string for API
        """
        return f"{date_str} {time_str}"

class EMAVWAPStrategy:
    """Main strategy class for backtesting EMA-VWAP crossover strategy"""
    
    def __init__(self, sl_buffer_pts: float = 5.0):
        self.sl_buffer_pts = sl_buffer_pts
        self.positions: Dict[str, List[Position]] = {}
        self.trades: List[Trade] = []
        self.daily_trade_count = {}
        self.max_trades_per_day = 25
        
    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate EMA3, EMA8, and VWAP indicators"""
        # Calculate EMAs
        df['ema3'] = df['close'].ewm(span=3, adjust=False).mean()
        df['ema8'] = df['close'].ewm(span=8, adjust=False).mean()
        
        # Calculate VWAP
        df['typical_price'] = (df['high'] + df['low'] + df['close']) / 3
        df['vwap_cumsum'] = (df['typical_price'] * df['volume']).cumsum()
        df['volume_cumsum'] = df['volume'].cumsum()
        df['vwap'] = df['vwap_cumsum'] / df['volume_cumsum']
        
        # Calculate crossovers
        df['ema3_above_ema8'] = df['ema3'] > df['ema8']
        df['ema3_below_ema8'] = df['ema3'] < df['ema8']
        df['ema3_cross_above_ema8'] = (df['ema3_above_ema8'] & ~df['ema3_above_ema8'].shift(1))
        df['ema3_cross_below_ema8'] = (df['ema3_below_ema8'] & ~df['ema3_below_ema8'].shift(1))
        
        # VWAP crossovers
        df['ema3_above_vwap'] = df['ema3'] > df['vwap']
        df['ema3_below_vwap'] = df['ema3'] < df['vwap']
        df['ema3_cross_above_vwap'] = (df['ema3_above_vwap'] & ~df['ema3_above_vwap'].shift(1))
        df['ema3_cross_below_vwap'] = (df['ema3_below_vwap'] & ~df['ema3_below_vwap'].shift(1))
        
        return df
    
    def check_retest(self, df: pd.DataFrame, current_idx: int, trigger_idx: int, position_type: str) -> bool:
        """Check if retest condition is met"""
        if current_idx <= trigger_idx:
            return False
            
        current_candle = df.iloc[current_idx]
        
        if position_type == 'long':
            # Check if low touches EMA3 or EMA8
            return (current_candle['low'] <= current_candle['ema3'] or 
                   current_candle['low'] <= current_candle['ema8'])
        else:  # short
            # Check if high touches EMA3 or EMA8
            return (current_candle['high'] >= current_candle['ema3'] or 
                   current_candle['high'] >= current_candle['ema8'])
    
    def check_vwap_retest(self, df: pd.DataFrame, current_idx: int, trigger_idx: int, position_type: str) -> bool:
        """Check if VWAP retest condition is met for add-on positions"""
        if current_idx <= trigger_idx:
            return False
            
        current_candle = df.iloc[current_idx]
        
        if position_type == 'long':
            # Check if low touches EMA3, EMA8, or VWAP
            return (current_candle['low'] <= current_candle['ema3'] or 
                   current_candle['low'] <= current_candle['ema8'] or
                   current_candle['low'] <= current_candle['vwap'])
        else:  # short
            # Check if high touches EMA3, EMA8, or VWAP
            return (current_candle['high'] >= current_candle['ema3'] or 
                   current_candle['high'] >= current_candle['ema8'] or
                   current_candle['high'] >= current_candle['vwap'])
    
    def can_trade_today(self, symbol: str, current_time: datetime) -> bool:
        """Check if we can still trade today based on daily limit"""
        date_key = current_time.date()
        if symbol not in self.daily_trade_count:
            self.daily_trade_count[symbol] = {}
        if date_key not in self.daily_trade_count[symbol]:
            self.daily_trade_count[symbol][date_key] = 0
        
        return self.daily_trade_count[symbol][date_key] < self.max_trades_per_day
    
    def increment_trade_count(self, symbol: str, current_time: datetime):
        """Increment daily trade count"""
        date_key = current_time.date()
        if symbol not in self.daily_trade_count:
            self.daily_trade_count[symbol] = {}
        if date_key not in self.daily_trade_count[symbol]:
            self.daily_trade_count[symbol][date_key] = 0
        self.daily_trade_count[symbol][date_key] += 1
    
    def enter_position(self, symbol: str, df: pd.DataFrame, idx: int, position_type: str, 
                      lots: int, label: str, breakout_candle_idx: int) -> Position:
        """Enter a new position"""
        current_candle = df.iloc[idx]
        breakout_candle = df.iloc[breakout_candle_idx]
        
        entry_price = current_candle['close']
        
        if position_type == 'long':
            stop_loss = breakout_candle['low'] - self.sl_buffer_pts
        else:
            stop_loss = breakout_candle['high'] + self.sl_buffer_pts
        
        position = Position(
            entry_price=entry_price,
            entry_time=current_candle.name,
            position_type=position_type,
            lots=lots,
            stop_loss=stop_loss,
            entry_candle_index=idx,
            position_label=label,
            breakout_candle_low=breakout_candle['low'],
            breakout_candle_high=breakout_candle['high']
        )
        
        if symbol not in self.positions:
            self.positions[symbol] = []
        self.positions[symbol].append(position)
        
        # Increment trade count
        self.increment_trade_count(symbol, current_candle.name)
        
        return position
    
    def exit_position(self, symbol: str, df: pd.DataFrame, idx: int, exit_reason: str):
        """Exit all positions for a symbol"""
        if symbol not in self.positions or not self.positions[symbol]:
            return
        
        current_candle = df.iloc[idx]
        exit_price = current_candle['close']
        
        for position in self.positions[symbol]:
            # Calculate P&L (simplified - using underlying price movement)
            if position.position_type == 'long':
                pnl = (exit_price - position.entry_price) * position.lots * 50  # Assuming 50 as multiplier
            else:
                pnl = (position.entry_price - exit_price) * position.lots * 50
            
            # Create trade record
            labels = [f"{position.position_label}_{position.position_type}"]
            trade = Trade(
                symbol=symbol,
                entry_time=position.entry_time,
                exit_time=current_candle.name,
                entry_price=position.entry_price,
                exit_price=exit_price,
                position_type=position.position_type,
                lots=position.lots,
                pnl=pnl,
                exit_reason=exit_reason,
                labels=labels
            )
            self.trades.append(trade)
        
        # Clear positions
        self.positions[symbol] = []
    
    def check_stop_loss(self, symbol: str, df: pd.DataFrame, idx: int) -> bool:
        """Check if stop loss is hit"""
        if symbol not in self.positions or not self.positions[symbol]:
            return False
        
        current_candle = df.iloc[idx]
        
        for position in self.positions[symbol]:
            if position.position_type == 'long':
                if current_candle['low'] <= position.stop_loss:
                    return True
            else:  # short
                if current_candle['high'] >= position.stop_loss:
                    return True
        
        return False
    
    def update_stop_loss_for_addon(self, symbol: str, df: pd.DataFrame, breakout_candle_idx: int, position_type: str):
        """Update stop loss for all positions when add-on is entered"""
        if symbol not in self.positions or not self.positions[symbol]:
            return
        
        breakout_candle = df.iloc[breakout_candle_idx]
        
        if position_type == 'long':
            new_sl = breakout_candle['low'] - self.sl_buffer_pts
        else:
            new_sl = breakout_candle['high'] + self.sl_buffer_pts
        
        for position in self.positions[symbol]:
            position.stop_loss = new_sl
    
    def backtest_symbol(self, symbol: str, df: pd.DataFrame) -> Dict:
        """Run backtest for a single symbol"""
        print(f"Backtesting {symbol}...")
        
        # Reset positions for this symbol
        self.positions[symbol] = []
        
        # Track trigger conditions
        long_trigger_idx = None
        short_trigger_idx = None
        vwap_long_trigger_idx = None
        vwap_short_trigger_idx = None
        
        for idx in range(len(df)):
            current_candle = df.iloc[idx]
            current_time = current_candle.name
            
            # Skip if not enough data for indicators
            if idx < 10:
                continue
            
            # Check for stop loss hit first
            if self.check_stop_loss(symbol, df, idx):
                self.exit_position(symbol, df, idx, "Stop Loss Hit")
                continue
            
            # Check for time-based exit (7 candles after entry)
            if symbol in self.positions and self.positions[symbol]:
                for position in self.positions[symbol]:
                    candles_since_entry = idx - position.entry_candle_index
                    if candles_since_entry >= 7:
                        self.exit_position(symbol, df, idx, "Time-based Exit (7 candles)")
                        break
                continue
            
            # Check if we can trade today
            if not self.can_trade_today(symbol, current_time):
                continue
            
            # Condition 1: Long Base Entry
            if (current_candle['ema3_cross_above_ema8'] and 
                current_candle['close'] > current_candle['ema3'] and 
                current_candle['close'] > current_candle['ema8']):
                long_trigger_idx = idx
            
            # Check for long retest
            if (long_trigger_idx is not None and 
                self.check_retest(df, idx, long_trigger_idx, 'long') and
                not (symbol in self.positions and self.positions[symbol])):
                
                self.enter_position(symbol, df, idx, 'long', 5, 'lpb', long_trigger_idx)
                long_trigger_idx = None
            
            # Condition 2: Short Base Entry  
            if (current_candle['ema3_cross_below_ema8'] and 
                current_candle['close'] < current_candle['ema3'] and 
                current_candle['close'] < current_candle['ema8']):
                short_trigger_idx = idx
            
            # Check for short retest
            if (short_trigger_idx is not None and 
                self.check_retest(df, idx, short_trigger_idx, 'short') and
                not (symbol in self.positions and self.positions[symbol])):
                
                self.enter_position(symbol, df, idx, 'short', 5, 'spb', short_trigger_idx)
                short_trigger_idx = None
            
            # Condition 3: Long Add-On Entry
            if (symbol in self.positions and self.positions[symbol] and 
                self.positions[symbol][0].position_type == 'long' and
                len(self.positions[symbol]) == 1):  # Only base position exists
                
                if (current_candle['vwap'] > current_candle['ema3'] and 
                    current_candle['vwap'] > current_candle['ema8'] and
                    current_candle['ema3_cross_above_vwap'] and
                    current_candle['close'] > current_candle['ema3'] and 
                    current_candle['close'] > current_candle['vwap']):
                    vwap_long_trigger_idx = idx
            
            # Check for long VWAP retest
            if (vwap_long_trigger_idx is not None and 
                self.check_vwap_retest(df, idx, vwap_long_trigger_idx, 'long')):
                
                self.enter_position(symbol, df, idx, 'long', 5, 'lpb_add', vwap_long_trigger_idx)
                self.update_stop_loss_for_addon(symbol, df, vwap_long_trigger_idx, 'long')
                vwap_long_trigger_idx = None
            
            # Condition 4: Short Add-On Entry
            if (symbol in self.positions and self.positions[symbol] and 
                self.positions[symbol][0].position_type == 'short' and
                len(self.positions[symbol]) == 1):  # Only base position exists
                
                if (current_candle['vwap'] < current_candle['ema3'] and 
                    current_candle['vwap'] < current_candle['ema8'] and
                    current_candle['ema3_cross_below_vwap'] and
                    current_candle['close'] < current_candle['ema3'] and 
                    current_candle['close'] < current_candle['vwap']):
                    vwap_short_trigger_idx = idx
            
            # Check for short VWAP retest
            if (vwap_short_trigger_idx is not None and 
                self.check_vwap_retest(df, idx, vwap_short_trigger_idx, 'short')):
                
                self.enter_position(symbol, df, idx, 'short', 5, 'spb_add', vwap_short_trigger_idx)
                self.update_stop_loss_for_addon(symbol, df, vwap_short_trigger_idx, 'short')
                vwap_short_trigger_idx = None
        
        # Close any remaining positions at the end
        if symbol in self.positions and self.positions[symbol]:
            self.exit_position(symbol, df, len(df)-1, "End of Data")
        
        return {"completed": True}
    
    def run_backtest(self, api: MStockAPI, symbols: List[str], from_date: str, to_date: str, 
                     start_time: str = "09:15", end_time: str = "15:30") -> pd.DataFrame:
        """
        Run backtest for all symbols
        
        Parameters:
        api: MStockAPI instance
        symbols: List of symbol names
        from_date: Start date (YYYY-MM-DD)
        to_date: End date (YYYY-MM-DD)
        start_time: Market start time (HH:MM)
        end_time: Market end time (HH:MM)
        """
        print(f"Starting backtest from {from_date} {start_time} to {to_date} {end_time}")
        print(f"Symbols: {symbols}")
        
        all_results = {}
        
        for symbol in symbols:
            # Format datetime for API
            from_datetime = api.format_datetime_for_api(from_date, start_time)
            to_datetime = api.format_datetime_for_api(to_date, end_time)
            
            # Fetch data
            df = api.get_historical_data(symbol, from_datetime, to_datetime)
            
            if df.empty:
                print(f"No data available for {symbol}")
                continue
            
            # Calculate indicators
            df = self.calculate_indicators(df)
            
            # Run backtest
            all_results[symbol] = self.backtest_symbol(symbol, df)
        
        # Convert trades to DataFrame
        trades_df = pd.DataFrame([
            {
                'Symbol': trade.symbol,
                'Entry_Time': trade.entry_time,
                'Exit_Time': trade.exit_time,
                'Entry_Price': trade.entry_price,
                'Exit_Price': trade.exit_price,
                'Position_Type': trade.position_type,
                'Lots': trade.lots,
                'PnL': trade.pnl,
                'Exit_Reason': trade.exit_reason,
                'Labels': ', '.join(trade.labels)
            } for trade in self.trades
        ])
        
        return trades_df
    
    def generate_performance_report(self, trades_df: pd.DataFrame) -> Dict:
        """Generate comprehensive performance metrics"""
        if trades_df.empty:
            return {"message": "No trades executed"}
        
        # Basic metrics
        total_trades = len(trades_df)
        winning_trades = len(trades_df[trades_df['PnL'] > 0])
        losing_trades = len(trades_df[trades_df['PnL'] < 0])
        
        total_pnl = trades_df['PnL'].sum()
        avg_pnl_per_trade = trades_df['PnL'].mean()
        
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        
        # Symbol-wise performance
        symbol_performance = trades_df.groupby('Symbol').agg({
            'PnL': ['sum', 'count', 'mean'],
        }).round(2)
        
        # Position type performance
        position_performance = trades_df.groupby('Position_Type').agg({
            'PnL': ['sum', 'count', 'mean'],
        }).round(2)
        
        # Daily trade count
        trades_df['Date'] = pd.to_datetime(trades_df['Entry_Time']).dt.date
        daily_trades = trades_df.groupby(['Symbol', 'Date']).size()
        
        report = {
            'Total_Trades': total_trades,
            'Winning_Trades': winning_trades,
            'Losing_Trades': losing_trades,
            'Win_Rate_%': round(win_rate, 2),
            'Total_PnL': round(total_pnl, 2),
            'Average_PnL_Per_Trade': round(avg_pnl_per_trade, 2),
            'Symbol_Performance': symbol_performance.to_dict(),
            'Position_Performance': position_performance.to_dict(),
            'Max_Daily_Trades_Per_Symbol': daily_trades.max() if not daily_trades.empty else 0
        }
        
        return report

# Example usage and configuration
def main():
    """Main function to run the backtester"""
    
    # Configuration
    API_KEY = "YOUR_MSTOCK_API_KEY_HERE"  # Replace with your actual API key
    JWT_TOKEN = "YOUR_JWT_TOKEN_HERE"     # Replace with your actual JWT token
    
    # Symbols to test (using the provided symbol tokens)
    SYMBOLS = ["NIFTY", "BANKNIFTY", "SENSEX", "MIDCPNIFTY"]
    
    # Date range for backtesting (adjust as needed)
    FROM_DATE = "2024-08-02"  # YYYY-MM-DD format
    TO_DATE = "2024-08-04"    # YYYY-MM-DD format
    START_TIME = "09:15"      # Market start time
    END_TIME = "15:30"        # Market end time
    
    # Strategy parameters
    SL_BUFFER_POINTS = 5.0
    
    try:
        # Initialize API and strategy
        api = MStockAPI(API_KEY, JWT_TOKEN)
        
        # Display available symbols
        print("Available symbols:")
        api.list_available_symbols()
        
        # You can add custom symbols if needed
        # api.add_custom_symbol("FINNIFTY", "10001111")
        
        strategy = EMAVWAPStrategy(sl_buffer_pts=SL_BUFFER_POINTS)
        
        # Run backtest
        trades_df = strategy.run_backtest(api, SYMBOLS, FROM_DATE, TO_DATE, START_TIME, END_TIME)
        
        # Generate performance report
        performance_report = strategy.generate_performance_report(trades_df)
        
        # Display results
        print("\n" + "="*50)
        print("BACKTEST RESULTS")
        print("="*50)
        
        print(f"Total Trades: {performance_report.get('Total_Trades', 0)}")
        print(f"Win Rate: {performance_report.get('Win_Rate_%', 0)}%")
        print(f"Total P&L: ₹{performance_report.get('Total_PnL', 0):,.2f}")
        print(f"Average P&L per Trade: ₹{performance_report.get('Average_PnL_Per_Trade', 0):,.2f}")
        
        # Display symbol-wise performance
        if 'Symbol_Performance' in performance_report:
            print("\nSymbol-wise Performance:")
            for symbol, metrics in performance_report['Symbol_Performance'].items():
                print(f"  {symbol}: Total P&L: ₹{metrics.get(('PnL', 'sum'), 0):,.2f}, "
                      f"Trades: {metrics.get(('PnL', 'count'), 0)}, "
                      f"Avg P&L: ₹{metrics.get(('PnL', 'mean'), 0):,.2f}")
        
        # Save detailed results
        if not trades_df.empty:
            filename = f'mstock_backtest_results_{FROM_DATE}_to_{TO_DATE}.csv'
            trades_df.to_csv(filename, index=False)
            print(f"\nDetailed results saved to: {filename}")
            
            # Display sample trades
            print(f"\nSample Trades (first 5):")
            print(trades_df.head().to_string(index=False))
        else:
            print("\nNo trades were executed during the backtest period.")
        
        return trades_df, performance_report
        
    except Exception as e:
        print(f"Error running backtest: {e}")
        import traceback
        traceback.print_exc()
        return None, None

# Additional utility functions
def validate_api_connection(api_key: str, jwt_token: str) -> bool:
    """Test API connection with a simple request"""
    try:
        api = MStockAPI(api_key, jwt_token)
        
        # Test with a small date range
        test_data = api.get_historical_data("NIFTY", "2024-08-02 09:15", "2024-08-02 09:20")
        
        if not test_data.empty:
            print("✅ API connection successful!")
            print(f"Test data shape: {test_data.shape}")
            return True
        else:
            print("❌ API connection failed - No data returned")
            return False
            
    except Exception as e:
        print(f"❌ API connection failed: {e}")
        return False

def get_sample_data_info(api_key: str, jwt_token: str):
    """Get sample data to understand the data structure"""
    try:
        api = MStockAPI(api_key, jwt_token)
        
        # Get small sample for each symbol
        for symbol in ["NIFTY", "BANKNIFTY"]:
            print(f"\n--- {symbol} Sample Data ---")
            df = api.get_historical_data(symbol, "2024-08-02 09:15", "2024-08-02 10:00")
            
            if not df.empty:
                print(f"Shape: {df.shape}")
                print(f"Columns: {list(df.columns)}")
                print("First few rows:")
                print(df.head(3))
                print(f"Price range: {df['low'].min():.2f} - {df['high'].max():.2f}")
            else:
                print("No data available")
                
    except Exception as e:
        print(f"Error getting sample data: {e}")

if __name__ == "__main__":
    # Uncomment below to test API connection first
    API_KEY = "Fny/eJmLvZfde9Edxn+k2fpxlPxAk4GG9e09w7z5IO8="
    JWT_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJVU0VSTkFNRSI6Ik1BNzYxODE4OCIsIkFQSVRZUEUiOiJUWVBFQiIsIm5iZiI6MTc1ODY5NjI4NCwiZXhwIjoxNzU4Njk2NTg0LCJpYXQiOjE3NTg2OTYyODR9.1kIkJUDKhirImdFbI3EBZReSK-3AlSoMCEUijwp-YEk"
    validate_api_connection(API_KEY, JWT_TOKEN)
    get_sample_data_info(API_KEY, JWT_TOKEN)
    
    # Run main backtest
    trades, performance = main()