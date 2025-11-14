"""
Quick test script to run a scraping session and analyze the output.
"""
import asyncio
import logging
import json
from pathlib import Path
from src.extension_scraper import ExtensionScraper

# Enable maximum debugging
logging.basicConfig(level=logging.DEBUG)

async def test_scrape():
    """Run a test scrape and save debug info."""
    print("=== STARTING TEST SCRAPE ===")
    
    try:
        # Create scraper
        scraper = ExtensionScraper('config.ini')
        print("✓ Scraper created")
        
        # Login
        logged_in = await scraper.login()
        if not logged_in:
            print("✗ Login failed!")
            return
        print("✓ Logged in")
        
        # Scrape home timeline
        print("\nScraping home timeline (max 10 tweets)...")
        result = await scraper.scrape_home_timeline(max_tweets=10)
        
        # Show results
        print(f"\n=== RESULTS ===")
        print(f"Tweets scraped: {result.get('tweet_count', 0)}")
        
        if result.get('tweets'):
            print("\nFirst tweet preview:")
            tweet = result['tweets'][0]
            print(f"  User: @{tweet.get('user', {}).get('username', 'unknown')}")
            print(f"  Text: {tweet.get('text', '')[:100]}...")
        else:
            print("\n⚠ No tweets found!")
            
        # Save result for analysis
        with open('test_scrape_result.json', 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2)
        print("\n✓ Results saved to test_scrape_result.json")
        
        # Cleanup
        await scraper.cleanup()
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_scrape())
