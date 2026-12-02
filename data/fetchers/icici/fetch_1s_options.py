import os
import time
import json
from datetime import datetime, timedelta
import pandas as pd
from dotenv import load_dotenv
from breeze_connect import BreezeConnect

# Rate limiting using exact limits for ICICI API
request_cnt = 0
start_time_minute = time.time()
start_time_day = time.time()

def rate_limit():
    """Enforce rate limits before making a request (100 req/min, 5000 req/day)"""
    global request_cnt, start_time_minute, start_time_day
    
    now = time.time()
    
    # Check per-minute limit (100 requests)
    if request_cnt % 100 == 0 and request_cnt > 0:
        elapsed = now - start_time_minute
        if elapsed < 60:
            print(f"Approaching minute rate limit. Sleeping for {60 - elapsed:.2f} seconds.")
            time.sleep(60 - elapsed)
        start_time_minute = time.time()
    
    # Check per-day limit (5000 requests)
    if request_cnt % 5000 == 0 and request_cnt > 0:
        elapsed = now - start_time_day
        if elapsed < 86400:
            print(f"Approaching daily rate limit. Sleeping for {86400 - elapsed:.2f} seconds.")
            time.sleep(86400 - elapsed)
        start_time_day = time.time()
    
    request_cnt += 1

def init_breeze():
    load_dotenv()
    api_key = os.getenv("ICICI_API_KEY")
    api_secret = os.getenv("ICICI_API_SECRET")
    session_token = os.getenv("ICICI_SESSION_TOKEN")
    
    if not all([api_key, api_secret, session_token]):
        raise ValueError("Please set ICICI_API_KEY, ICICI_API_SECRET, and ICICI_SESSION_TOKEN in your .env file")
        
    breeze = BreezeConnect(api_key=api_key)
    breeze.generate_session(api_secret=api_secret, session_token=session_token)
    return breeze

def get_nifty_thursdays(start_date, end_date):
    """Returns a list of Thursday dates between start_date and end_date."""
    expiries = []
    current_date = start_date
    # Find first Thursday
    while current_date.weekday() != 3:  # 3 is Thursday
        current_date += timedelta(days=1)
        
    while current_date <= end_date:
        expiries.append(current_date)
        current_date += timedelta(days=7)
    return expiries

def get_nifty_spot_price(breeze, target_date):
    """Fetches the 1-day OHLC for NIFTY to determine the closing spot price."""
    rate_limit()
    day_str = target_date.strftime("%Y-%m-%d")
    from_iso = f"{day_str}T00:00:00.000Z"
    to_iso = f"{day_str}T23:59:59.000Z"
    
    data = breeze.get_historical_data_v2(
        interval="1day",
        from_date=from_iso,
        to_date=to_iso,
        stock_code="NIFTY",
        exchange_code="NSE",
        product_type="cash"
    )
    
    if data and data.get("Success"):
        try:
            close_price = float(data["Success"][0]["close"])
            return close_price
        except (KeyError, IndexError, ValueError):
            return None
    return None

def load_state(state_file):
    if os.path.exists(state_file):
        with open(state_file, "r") as f:
            return json.load(f)
    return {}

def save_state(state_file, state):
    with open(state_file, "w") as f:
        json.dump(state, f, indent=4)

def fetch_1s_options_data(breeze, stock_code, expiry_date, strike_price, right, target_date):
    rate_limit()
    day_str = target_date.strftime("%Y-%m-%d")
    from_iso = f"{day_str}T09:15:00.000Z"
    to_iso = f"{day_str}T15:30:00.000Z"
    
    expiry_iso = f"{expiry_date.strftime('%Y-%m-%d')}T06:00:00.000Z"
    
    data = breeze.get_historical_data_v2(
        interval="1second",
        from_date=from_iso,
        to_date=to_iso,
        stock_code=stock_code,
        exchange_code="NFO",
        product_type="options",
        expiry_date=expiry_iso,
        right=right,
        strike_price=str(strike_price)
    )
    
    if data and data.get("Success"):
        return pd.DataFrame(data["Success"])
    return pd.DataFrame()

def fetch_massive_options_data(breeze):
    stock_code = "NIFTY"
    output_dir = os.path.join(os.path.dirname(__file__), "..", "..", "storage", "options", "icici", stock_code)
    os.makedirs(output_dir, exist_ok=True)
    
    state_file = os.path.join(output_dir, "fetch_state.json")
    state = load_state(state_file)
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=5 * 365)
    
    expiries = get_nifty_thursdays(start_date, end_date)
    
    # We will fetch data for each expiry, for the 7 days leading up to it
    for expiry in expiries:
        expiry_str = expiry.strftime("%Y-%m-%d")
        if expiry_str not in state:
            state[expiry_str] = {}
            
        for i in range(7):
            target_date = expiry - timedelta(days=6-i)
            target_str = target_date.strftime("%Y-%m-%d")
            
            # Skip weekends
            if target_date.weekday() >= 5:
                continue
                
            if target_str in state[expiry_str] and state[expiry_str][target_str].get("completed"):
                continue
                
            print(f"Processing Expiry: {expiry_str}, Date: {target_str}")
            
            spot = get_nifty_spot_price(breeze, target_date)
            if not spot:
                print(f"Could not get spot price for {target_str}. Skipping.")
                continue
                
            atm = int(round(spot / 50.0) * 50)
            strikes = [atm + (j * 50) for j in range(-10, 11)] # +/- 10 strikes
            
            day_data = []
            
            for strike in strikes:
                for right in ["Call", "Put"]:
                    try:
                        df = fetch_1s_options_data(breeze, stock_code, expiry, strike, right, target_date)
                        if not df.empty:
                            day_data.append(df)
                    except Exception as e:
                        print(f"Error fetching {strike} {right}: {e}")
                    time.sleep(0.2) # Polite delay
            
            if day_data:
                combined_df = pd.concat(day_data, ignore_index=True)
                
                date_dir = os.path.join(output_dir, expiry_str)
                os.makedirs(date_dir, exist_ok=True)
                
                file_path = os.path.join(date_dir, f"{target_str}.csv")
                combined_df.to_csv(file_path, index=False)
                print(f"Saved {len(combined_df)} rows to {file_path}")
            
            if target_str not in state[expiry_str]:
                state[expiry_str][target_str] = {}
            state[expiry_str][target_str]["completed"] = True
            save_state(state_file, state)

if __name__ == "__main__":
    try:
        breeze = init_breeze()
        print("Starting massive fetch loop. This will take a long time and uses the rate limiter.")
        fetch_massive_options_data(breeze)
    except Exception as e:
        print(f"Fatal Error: {e}")
