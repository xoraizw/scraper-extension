#!/usr/bin/env python3
"""
Verify that exported JSON contains no duplicate tweets.
Usage: python verify_no_duplicates.py <json_file>
"""

import sys
import json
from collections import Counter
from pathlib import Path


def verify_no_duplicates(json_file: str) -> dict:
    """
    Analyze a Twitter data JSON file for duplicate tweet IDs.
    
    Returns:
        dict: Analysis results with keys:
            - total_tweets: Total number of tweets
            - unique_ids: Number of unique tweet IDs
            - duplicates_count: Number of duplicate occurrences
            - duplicate_ids: Dictionary of {tweet_id: count} for duplicates
            - has_duplicates: Boolean indicating if duplicates exist
    """
    try:
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Extract tweet IDs
        if 'data' in data and isinstance(data['data'], list):
            tweets = data['data']
        elif isinstance(data, list):
            tweets = data
        else:
            print(f"❌ Error: Unexpected JSON structure")
            return None
        
        if not tweets:
            print(f"⚠️  Warning: No tweets found in {json_file}")
            return None
        
        # Count tweet IDs
        tweet_ids = [tweet.get('id', '') for tweet in tweets if tweet.get('id')]
        id_counts = Counter(tweet_ids)
        
        # Find duplicates
        duplicate_ids = {tid: count for tid, count in id_counts.items() if count > 1}
        
        # Calculate stats
        total_tweets = len(tweets)
        total_ids = len(tweet_ids)
        unique_ids = len(id_counts)
        duplicates_count = total_ids - unique_ids
        
        results = {
            'total_tweets': total_tweets,
            'total_ids': total_ids,
            'unique_ids': unique_ids,
            'duplicates_count': duplicates_count,
            'duplicate_ids': duplicate_ids,
            'has_duplicates': len(duplicate_ids) > 0
        }
        
        return results
        
    except FileNotFoundError:
        print(f"❌ Error: File not found: {json_file}")
        return None
    except json.JSONDecodeError as e:
        print(f"❌ Error: Invalid JSON in {json_file}: {e}")
        return None
    except Exception as e:
        print(f"❌ Error: {e}")
        return None


def print_results(results: dict, json_file: str):
    """Print analysis results in a formatted way."""
    if not results:
        return
    
    print("=" * 70)
    print(f"DUPLICATE TWEET ANALYSIS")
    print("=" * 70)
    print(f"File: {json_file}")
    print(f"Total tweets: {results['total_tweets']}")
    print(f"Total tweet IDs: {results['total_ids']}")
    print(f"Unique tweet IDs: {results['unique_ids']}")
    print(f"Duplicates found: {results['duplicates_count']}")
    print("=" * 70)
    
    if results['has_duplicates']:
        print("❌ DUPLICATES DETECTED!")
        print(f"\nFound {len(results['duplicate_ids'])} tweet ID(s) with duplicates:")
        for tweet_id, count in sorted(results['duplicate_ids'].items(), 
                                       key=lambda x: x[1], reverse=True)[:10]:
            print(f"  - Tweet ID {tweet_id}: appears {count} times")
        
        if len(results['duplicate_ids']) > 10:
            print(f"  ... and {len(results['duplicate_ids']) - 10} more")
        
        print("\n🔧 Action Required:")
        print("   Duplicate tweets should not exist. This indicates a bug.")
        print("   Please report this issue with the log files.")
        return False
    else:
        print("✅ NO DUPLICATES FOUND!")
        print("\n🎉 Success:")
        print(f"   All {results['unique_ids']} tweets have unique IDs.")
        print("   Data quality is verified.")
        return True


def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        print("Usage: python verify_no_duplicates.py <json_file>")
        print("\nExample:")
        print("  python verify_no_duplicates.py data/twitter_data_2025-11-12.json")
        sys.exit(1)
    
    json_file = sys.argv[1]
    
    if not Path(json_file).exists():
        print(f"❌ Error: File not found: {json_file}")
        print(f"\nAvailable JSON files in data/ directory:")
        data_dir = Path("data")
        if data_dir.exists():
            json_files = list(data_dir.glob("*.json"))
            if json_files:
                for f in sorted(json_files)[:10]:
                    print(f"  - {f}")
            else:
                print("  (No JSON files found)")
        sys.exit(1)
    
    results = verify_no_duplicates(json_file)
    if results:
        success = print_results(results, json_file)
        sys.exit(0 if success else 1)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()

