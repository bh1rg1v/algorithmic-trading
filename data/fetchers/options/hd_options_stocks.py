import os
import csv
import json
import time
from dotenv import load_dotenv
import pandas as pd
import requests

'''

List of some important instrument_keys

    1) NIFTY50  -   NSE_INDEX|Nifty 50
    2) SENSEX30 -   BSE_INDEX|SENSEX

'''

load_dotenv()

token1 = os.getenv("UPSTOX_TOKEN_1")
token2 = os.getenv("UPSTOX_TOKEN_2")
token3 = os.getenv("UPSTOX_TOKEN_3")
token4 = os.getenv("UPSTOX_TOKEN_4")
token5 = os.getenv("UPSTOX_TOKEN_5")

ACCESS_TOKENS = [t for t in [token1, token2, token3, token4, token5] if t]
current_token_index = 0
cycle_start_time = time.time()

session = requests.Session()

def get_headers():
    return {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {ACCESS_TOKENS[current_token_index]}',
        'Accept': 'application/json'
    }

def switch_token():
    global current_token_index, cycle_start_time
    
    current_token_index += 1
    
    if current_token_index >= len(ACCESS_TOKENS):
        cycle_end_time = time.time()
        elapsed = cycle_end_time - cycle_start_time
        
        if elapsed < 1800:
            wait_time = 1800 - elapsed
            print(f"\nAll {len(ACCESS_TOKENS)} tokens exhausted. Waiting {wait_time:.2f} seconds to complete 30-minute cycle...")
            time.sleep(wait_time)
        
        current_token_index = 0
        cycle_start_time = time.time()
        print(f"\nRestarting cycle with Token 1")
    else:
        print(f"\nSwitching to Token {current_token_index + 1}/{len(ACCESS_TOKENS)}. Waiting 5 seconds...")
        # time.sleep(5)

def fetch_url(url, params=None, max_retries=5):
    """Fetch URL using session and handle 429 token rotation automatically."""
    retries = 0
    while retries < max_retries:
        try:
            response = session.get(url, params=params, headers=get_headers(), timeout=15)
            if response.status_code == 200:
                return response
            elif response.status_code == 429:
                print(f"Rate limited (429). Switching token...")
                switch_token()
                retries += 1
            else:
                return response
        except Exception as e:
            print(f"Request exception for {url}: {e}")
            retries += 1
            time.sleep(1)
    return None

# Tracking file configuration
TRACKING_FILE = r"D:\github\algorithmic-trading\data\storage\options\stocks\fetched_stocks.txt"
SEVEN_DAYS_SECONDS = 0 * 24 * 60 * 60

def load_tracking_log():
    tracking = {}
    if os.path.exists(TRACKING_FILE):
        try:
            with open(TRACKING_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and "," in line:
                        parts = line.split(",")
                        stock_name = parts[0].strip()
                        try:
                            timestamp = float(parts[1].strip())
                            tracking[stock_name] = timestamp
                        except ValueError:
                            pass
        except Exception as e:
            print(f"Warning: Could not read tracking file: {e}")
    return tracking

def update_tracking_log(stock_names):
    os.makedirs(os.path.dirname(TRACKING_FILE), exist_ok=True)
    tracking = load_tracking_log()
    now = time.time()
    for name in stock_names:
        tracking[name] = now
    
    with open(TRACKING_FILE, "w", encoding="utf-8") as f:
        for name, ts in tracking.items():
            f.write(f"{name},{ts:.2f}\n")

def is_stock_fresh(stock_name, tracking_dict):
    if stock_name in tracking_dict:
        last_fetched = tracking_dict[stock_name]
        if (time.time() - last_fetched) < SEVEN_DAYS_SECONDS:
            return True
    return False

# Load stock instruments
keys_path = r"D:\github\algorithmic-trading\broker\upstox\instruments\fno.csv"
keys = pd.read_csv(keys_path)
keys = keys[~(keys["asset_key"].str.contains("INDEX"))][["name", "asset_key"]]
keys = keys.drop_duplicates(subset="name")
keys_dict = keys.set_index("name")["asset_key"].to_dict()

# Execution configuration
BATCH_SIZE = 10

all_stock_names = list(keys_dict.keys())

print(f"Total stocks loaded: {len(all_stock_names)}")

tracking_log = load_tracking_log()

url_expiries = 'https://api.upstox.com/v2/expired-instruments/expiries'
url_contracts = 'https://api.upstox.com/v2/expired-instruments/option/contract'

local_output_base = r"D:\github\algorithmic-trading\data\storage\options\stocks"

created_dirs = set()

def ensure_dir(path):
    if path not in created_dirs:
        os.makedirs(path, exist_ok=True)
        created_dirs.add(path)

global_start = time.time()
total_batches = (len(all_stock_names) + BATCH_SIZE - 1) // BATCH_SIZE

for batch_idx in range(0, len(all_stock_names), BATCH_SIZE):
    batch_stocks = all_stock_names[batch_idx:batch_idx + BATCH_SIZE]
    batch_num = (batch_idx // BATCH_SIZE) + 1

    print(f"\n==========================================")
    print(f"Processing Batch {batch_num}/{total_batches} ({len(batch_stocks)} stocks): {batch_stocks}")
    print(f"==========================================")

    # Refresh tracking log status
    tracking_log = load_tracking_log()

    pending_stocks = []
    for stock in batch_stocks:
        if is_stock_fresh(stock, tracking_log):
            last_ts = tracking_log[stock]
            days_ago = (time.time() - last_ts) / 86400.0
            print(f"Skipping {stock}: Fetched {days_ago:.1f} days ago (within 7 days).")
        else:
            pending_stocks.append(stock)

    if not pending_stocks:
        print(f"All stocks in Batch {batch_num} are fresh. Moving to next batch.")
        continue

    # Step 1: Fetch expiries for pending stocks in this batch
    batch_instruments = {}
    for name in pending_stocks:
        stock_dir = os.path.join(local_output_base, name)
        print(f"Fetching expiries for: {name} | Saving to: {stock_dir}")
        asset_key = keys_dict[name]
        params = {'instrument_key': asset_key}
        resp = fetch_url(url_expiries, params=params)

        if resp and resp.status_code == 200:
            dates = sorted(resp.json().get('data', []))
            batch_instruments[name] = {
                'instrument_key': asset_key,
                'expiry_dates': dates
            }
        else:
            status = resp.status_code if resp else 'No response'
            text = resp.text if resp else ''
            print(f"Error fetching expiries for {name}: {status} - {text}")

    # Step 2: Fetch contracts for pending stocks in this batch
    batch_contracts = []
    for name, info in batch_instruments.items():
        if name == "ANGEL ONE LIMITED":
            continue
        print(f"Fetching contracts for: {name}")
        instrument_key = info['instrument_key']

        for expiry in info.get('expiry_dates', []):
            params = {
                'instrument_key': instrument_key,
                'expiry_date': expiry
            }
            resp = fetch_url(url_contracts, params=params)

            if resp and resp.status_code == 200:
                data = resp.json()
                for contract in data.get('data', []):
                    batch_contracts.append({
                        'underlying_symbol': contract['underlying_symbol'],
                        'strike_price': contract['strike_price'],
                        'option_type': contract['instrument_type'],
                        'expiry_date': contract['expiry'],
                        'trading_symbol': contract['trading_symbol'],
                        'expired_instrument_key': contract['instrument_key']
                    })
            else:
                status = resp.status_code if resp else 'No response'
                text = resp.text if resp else ''
                print(f"Error fetching contract for {name} expiry {expiry}: {status} - {text}")

    # Step 3: Fetch historical candles for batch contracts
    print(f"Total contracts for Batch {batch_num}: {len(batch_contracts)}")

    # Pre-scan existing files in local_output_base for O(1) in-memory checks
    existing_files_set = set()
    if os.path.exists(local_output_base):
        for root, _, files in os.walk(local_output_base):
            for f in files:
                if f.endswith('.csv'):
                    existing_files_set.add(os.path.normpath(os.path.join(root, f)))

    success_cnt = 0
    existing_cnt = 0

    for contract in batch_contracts:
        interval = '1minute'
        from_date = '2020-02-24'

        instrument_key = contract['expired_instrument_key']
        to_date = contract['expiry_date']

        underlying = contract['underlying_symbol']
        symbol = contract['trading_symbol'].replace(" ", "_")
        expiry = contract['expiry_date']

        local_output_folder = os.path.join(local_output_base, underlying, expiry)
        filename_local = os.path.normpath(os.path.join(local_output_folder, f"{symbol}.csv"))

        if filename_local in existing_files_set:
            existing_cnt += 1
            if existing_cnt % 500 == 0 or existing_cnt == len(batch_contracts):
                print(f"\tExisting contracts: {existing_cnt}/{len(batch_contracts)}")
            continue

        ensure_dir(local_output_folder)

        url_candle = f'https://api.upstox.com/v2/expired-instruments/historical-candle/{instrument_key}/{interval}/{to_date}/{from_date}'
        resp = fetch_url(url_candle)

        if resp and resp.status_code == 200:
            data = resp.json()
            candles = data.get('data', {}).get('candles', [])
            if candles:
                with open(filename_local, mode='w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    writer.writerow(['timestamp', 'open', 'high', 'low', 'close', 'volume', 'oi'])
                    writer.writerows(reversed(candles))
                # print(f"Saved: {filename_local}")
                # exit()
            else:
                # print(f"No candles data for: {filename_local}")
                pass
            success_cnt += 1
            if success_cnt % 100 == 0:
                print(f"\t\tFetched {success_cnt} so far")
                # exit()
        elif resp and resp.status_code == 500:
            print(f"Server error - Expiry: {expiry}, Contract: {contract['trading_symbol']}")
        else:
            status = resp.status_code if resp else 'No response'
            print(f"Error {status} for {symbol}")

    # Update tracking log for successfully processed stocks in this batch
    update_tracking_log(pending_stocks)
    print(f"Completed Batch {batch_num}. Updated tracking log for {len(pending_stocks)} stocks.")

total_elapsed = time.time() - global_start
print(f"\nAll batches finished in {total_elapsed:.2f} seconds.")
