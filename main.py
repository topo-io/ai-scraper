import asyncio
import json
from pathlib import Path

from dotenv import load_dotenv

from services.scraper import ScraperService
from utils import display_result, load_domains

# Load environment variables from .env file
load_dotenv()

IMPORT_LIMIT = 1000  # Process all 1000 URLs
DOMAIN_LIST_PATH = Path("data", "domains.csv")
OUTPUT_PATH = Path("data", "results.json")


async def main():
    # Load domains
    domains = await load_domains(DOMAIN_LIST_PATH, IMPORT_LIMIT)
    print(f"Loaded {len(domains)} domains\n")

    # Initialize scraper
    scraper = ScraperService()

    try:
        # Scrape all URLs concurrently
        print("Starting scraping process...")
        results = await scraper.scrape_urls(domains)

        # Display results
        print("\n" + "=" * 80)
        print("RESULTS")
        print("=" * 80 + "\n")

        success_count = 0
        failure_count = 0

        for result in results:
            display_result(result)
            if result.success:
                success_count += 1
            else:
                failure_count += 1

        # Save results to JSON file
        output_data = [result.model_dump() for result in results]
        with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)

        # Display summary
        print("\n" + "=" * 80)
        print("SUMMARY")
        print("=" * 80)
        print(f"Total URLs processed: {len(results)}")
        print(f"Successful: {success_count} ({success_count / len(results) * 100:.1f}%)")
        print(f"Failed: {failure_count} ({failure_count / len(results) * 100:.1f}%)")
        print(f"\nResults saved to: {OUTPUT_PATH}")

    finally:
        # Close HTTP client
        await scraper.close()


if __name__ == "__main__":
    asyncio.run(main())
