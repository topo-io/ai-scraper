import asyncio
import json
from pathlib import Path

from services.scraper import ScraperService, ScrapingResult
from services.validator import print_quality_report, validate_result
from utils import display_result, load_domains

IMPORT_LIMIT = 1000
DOMAIN_LIST_PATH = Path("data", "domains.csv")
OUTPUT_PATH = Path("data", "results.json")


async def main():
    domains = await load_domains(DOMAIN_LIST_PATH, IMPORT_LIMIT)
    print(f"Loaded {len(domains)} domains\n")

    scraper = ScraperService(concurrency=20)

    try:
        tasks = [scraper.scrape_url(domain) for domain in domains]
        results: list[ScrapingResult] = await asyncio.gather(*tasks)
    finally:
        await scraper.close()

    for result in results:
        display_result(result)

    # Save results to JSON
    output = [result.model_dump() for result in results]
    OUTPUT_PATH.write_text(json.dumps(output, indent=2, ensure_ascii=False))

    # Summary
    success_count = sum(1 for r in results if r.success)
    print(f"\n{'='*50}")
    print(f"Total: {len(results)} | Success: {success_count} | Failed: {len(results) - success_count}")
    print(f"Results saved to {OUTPUT_PATH}")

    # Data quality evaluation
    scores = [validate_result(r) for r in results]
    print_quality_report(scores)


if __name__ == "__main__":
    asyncio.run(main())
