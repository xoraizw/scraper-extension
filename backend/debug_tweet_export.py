"""
Debug script to export one scraped tweet to see its structure.
Run this AFTER you've scraped some tweets.
"""
import json
from pathlib import Path

# Try to get scraped data from the API server's memory
# Or read from a recent scrape

print("=== Tweet Structure Debugger ===\n")

# Check if there's any scraped data
data_dir = Path("data")
if data_dir.exists():
    json_files = list(data_dir.glob("*.json"))
    if json_files:
        print(f"Found {len(json_files)} JSON files in data/")
        latest = max(json_files, key=lambda p: p.stat().st_mtime)
        print(f"Reading: {latest}\n")
        
        with open(latest, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        if 'tweets' in data and data['tweets']:
            first_tweet = data['tweets'][0]
            print("First tweet structure:")
            print(json.dumps(first_tweet, indent=2))
            
            print("\n=== USER DATA CHECK ===")
            if 'user' in first_tweet:
                user = first_tweet['user']
                print(f"Username: '{user.get('username', 'MISSING')}'")
                print(f"Display name: '{user.get('display_name', 'MISSING')}'")
                print(f"User ID: '{user.get('id', 'MISSING')}'")
                print(f"\nAll user keys: {list(user.keys())}")
            else:
                print("NO USER DATA FOUND!")
                print(f"Tweet keys: {list(first_tweet.keys())}")
        else:
            print("No tweets found in data!")
    else:
        print("No JSON files found in data/")
else:
    print("data/ directory doesn't exist yet")

print("\n" + "="*50)
print("If username/display_name are empty, please share this output!")

