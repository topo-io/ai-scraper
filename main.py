import asyncio
import json
import os
from datetime import datetime
from pathlib import Path

from services.quality import DataQualityValidator
from services.scraper import ScraperService
from utils import display_result, load_domains

IMPORT_LIMIT = None  # Set to None to process all domains
DOMAIN_LIST_PATH = Path("data", "domains.csv")
OUTPUT_DIR = Path("data", "results")


async def main():
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("❌ Error: OPENAI_API_KEY environment variable is not set")
        print("Please set your OpenAI API key: export OPENAI_API_KEY='your-key'")
        return

    domains = await load_domains(DOMAIN_LIST_PATH, IMPORT_LIMIT)
    print(f"Loaded {len(domains)} domains")
    print(f"Starting scraping with max 50 concurrent requests...\n")

    scraper = ScraperService(api_key=api_key, max_concurrent=50)

    start_time = datetime.now()
    tasks = [scraper.scrape_url(domain) for domain in domains]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    success_count = 0
    error_count = 0
    high_quality_count = 0
    all_results = []
    total_quality_score = 0.0

    for i, result in enumerate(results):
        if isinstance(result, Exception):
            error_result = {
                "url": domains[i],
                "success": False,
                "error": str(result),
            }
            all_results.append(error_result)
            error_count += 1
            print(f"❌  {domains[i]} -> Exception: {result}")
        else:
            result_dict = result.model_dump()

            if result.success and result.data:
                quality_metrics = DataQualityValidator.validate(result.data)
                result_dict["quality"] = quality_metrics.model_dump()
                total_quality_score += quality_metrics.score
                if quality_metrics.is_high_quality:
                    high_quality_count += 1

            all_results.append(result_dict)
            display_result(result)

            if result.success:
                success_count += 1
            else:
                error_count += 1

    elapsed = (datetime.now() - start_time).total_seconds()

    print("\n" + "=" * 60)
    print(f"📊 Summary:")
    print(f"   Total URLs: {len(domains)}")
    print(f"   ✅ Successful: {success_count} ({success_count/len(domains)*100:.1f}%)")
    print(f"   ❌ Failed: {error_count} ({error_count/len(domains)*100:.1f}%)")
    print(f"   ⏱️  Time elapsed: {elapsed:.1f}s")
    print(f"   🚀 Average: {len(domains)/elapsed:.1f} URLs/s")
    print(f"\n📈 Data Quality:")
    if success_count > 0:
        avg_quality = total_quality_score / success_count
        print(f"   Average quality score: {avg_quality:.2f}/1.00")
        print(f"   High quality results: {high_quality_count}/{success_count} ({high_quality_count/success_count*100:.1f}%)")
    else:
        print(f"   No successful results to evaluate")
    print("=" * 60)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_file = OUTPUT_DIR / f"results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(all_results, f, indent=2)
    print(f"\n💾 Results saved to: {output_file}")


if __name__ == "__main__":
    asyncio.run(main())
