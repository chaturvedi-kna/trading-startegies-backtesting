import pandas as pd
import numpy as np
import requests
import json
from datetime import datetime, timedelta
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import warnings
import base64
warnings.filterwarnings('ignore')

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
    
    def test_connection(self) -> bool:
        """Test basic API connectivity"""
        try:
            # Try a simple endpoint first
            test_endpoint = f"{self.base_url}/user/profile"  # or another simple endpoint
            
            if self.debug:
                print(f"🔗 Testing connection to: {test_endpoint}")
                print(f"🔑 Using API Key: {self.api_key[:10]}...")
                print(f"🎫 Using JWT Token: {self.jwt_token[:50]}...")
            
            response = self.session.get(test_endpoint)
            
            if self.debug:
                print(f"📡 Response Status: {response.status_code}")
                print(f"📄 Response Headers: {dict(response.headers)}")
                if response.status_code != 200:
                    print(f"❌ Response Text: {response.text}")
            
            return response.status_code == 200
            
        except Exception as e:
            if self.debug:
                print(f"❌ Connection test failed: {e}")
            return False
    
    def get_historical_data(self, symbol: str, from_date: str, to_date: str, interval: str = "ONE_MINUTE") -> pd.DataFrame:
        """
        Fetch historical data from MStock API with enhanced error handling
        """
        endpoint = f"{self.base_url}/instruments/historical"
        
        # Get symbol token
        if symbol not in self.symbol_tokens:
            print(f"❌ Symbol {symbol} not found in symbol tokens mapping")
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
        
        if self.debug:
            print(f"🚀 Requesting data for {symbol}")
            print(f"📡 Endpoint: {endpoint}")
            print(f"📦 Payload: {json.dumps(payload, indent=2)}")
            print(f"🔗 Headers: {dict(self.session.headers)}")
        
        try:
            response = self.session.post(endpoint, json=payload)
            
            if self.debug:
                print(f"📊 Response Status: {response.status_code}")
                print(f"📄 Response Headers: {dict(response.headers)}")
            
            # Enhanced error handling
            if response.status_code == 401:
                print(f"❌ 401 Unauthorized for {symbol}")
                print("Possible causes:")
                print("  - JWT token expired (most likely)")
                print("  - Invalid API key")
                print("  - Incorrect authentication headers")
                print("  - Account permissions issue")
                return pd.DataFrame()
            
            elif response.status_code == 403:
                print(f"❌ 403 Forbidden for {symbol}")
                print("Possible causes:")
                print("  - Insufficient permissions")
                print("  - Rate limit exceeded")
                return pd.DataFrame()
            
            elif response.status_code == 400:
                print(f"❌ 400 Bad Request for {symbol}")
                print(f"Response: {response.text}")
                return pd.DataFrame()
            
            response.raise_for_status()
            
            data = response.json()
            
            if self.debug:
                print(f"📋 API Response Keys: {list(data.keys())}")
                print(f"📊 API Status: {data.get('status', 'N/A')}")
            
            # Check response status
            if data.get('status') == 'false' or data.get('status') == False:
                print(f"❌ API Error for {symbol}: {data.get('message', 'Unknown error')}")
                return pd.DataFrame()
            
            # Convert to DataFrame
            if 'data' in data and 'candles' in data['data'] and data['data']['candles']:
                candles = data['data']['candles']
                
                if self.debug:
                    print(f"📈 Received {len(candles)} candles for {symbol}")
                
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
                
                print(f"✅ Successfully fetched {len(df)} candles for {symbol}")
                return df
            else:
                print(f"❌ No candle data returned for {symbol}")
                if self.debug and 'data' in data:
                    print(f"Available data keys: {list(data['data'].keys()) if data['data'] else 'No data'}")
                return pd.DataFrame()
                
        except requests.exceptions.RequestException as e:
            print(f"❌ API request failed for {symbol}: {e}")
            return pd.DataFrame()
        except Exception as e:
            print(f"❌ Error processing data for {symbol}: {e}")
            if self.debug:
                import traceback
                traceback.print_exc()
            return pd.DataFrame()
    
    def refresh_token_guidance(self):
        """Provide guidance on refreshing the JWT token"""
        print("\n🔄 How to refresh your JWT Token:")
        print("1. Log into your MStock trading account")
        print("2. Go to API Settings or Developer Console")
        print("3. Generate a new JWT token")
        print("4. Update the JWT_TOKEN variable in your code")
        print("5. JWT tokens typically expire every 5-30 minutes")
        print("\nAlternatively, if MStock provides a token refresh endpoint,")
        print("you can implement automatic token refresh.")

# Enhanced validation function
def validate_api_connection_enhanced(api_key: str, jwt_token: str) -> bool:
    """Enhanced API connection validation with detailed debugging"""
    try:
        print("🔍 Starting enhanced API validation...")
        
        api = MStockAPI(api_key, jwt_token, debug=True)
        
        # Test basic connection first
        if not api.test_connection():
            print("❌ Basic connection test failed")
            api.refresh_token_guidance()
            return False
        
        print("✅ Basic connection test passed")
        
        # Test with historical data
        print("📊 Testing historical data fetch...")
        test_data = api.get_historical_data("NIFTY", "2024-08-02 09:15", "2024-08-02 09:20")
        
        if not test_data.empty:
            print("✅ API connection and data fetch successful!")
            print(f"📊 Test data shape: {test_data.shape}")
            print(f"📈 Sample data:")
            print(test_data.head(2))
            return True
        else:
            print("❌ API connection test failed - No data returned")
            api.refresh_token_guidance()
            return False
            
    except Exception as e:
        print(f"❌ API validation failed: {e}")
        import traceback
        traceback.print_exc()
        return False

# Modified main function with better error handling
def main_enhanced():
    """Enhanced main function with better error handling"""
    
    # Configuration - UPDATE THESE WITH YOUR FRESH CREDENTIALS
    API_KEY = "Fny/eJmLvZfde9Edxn+k2fpxlPxAk4GG9e09w7z5IO8="  # Replace with your actual API key
    JWT_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJVU0VSTkFNRSI6Ik1BNzYxODE4OCIsIkFQSVRZUEUiOiJUWVBFQiIsIm5iZiI6MTc1ODY5NTM0NCwiZXhwIjoxNzU4Njk1NjQ0LCJpYXQiOjE3NTg2OTUzNDR9.VD25q-ggk8h-Ay5n61mMDfLY4kiCmyRP5mB_C_lriqo"     # Replace with your FRESH JWT token
    
    print("⚠️  IMPORTANT: Make sure you have fresh credentials!")
    print("JWT tokens typically expire every 5-30 minutes.\n")
    
    # Test connection first
    if not validate_api_connection_enhanced(API_KEY, JWT_TOKEN):
        print("❌ Cannot proceed with backtest due to authentication issues.")
        print("Please update your credentials and try again.")
        return None, None
    
    # If connection is successful, proceed with backtest
    # ... rest of your backtest code ...
    print("✅ Ready to proceed with backtest!")
    
if __name__ == "__main__":
    main_enhanced()