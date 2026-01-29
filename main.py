import asyncio
import os
import sys
from pathlib import Path

from services.processor import process_urls, save_results
from utils import load_domains

IMPORT_LIMIT = 50
DOMAIN_LIST_PATH = Path("data", "domains.csv")
OUTPUT_PATH = "data/results.json"


async def main():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("Warning: OPENAI_API_KEY not set, AI extraction will fail")

    domains = await load_domains(DOMAIN_LIST_PATH, IMPORT_LIMIT)
    print(f"Loaded {len(domains)} domains")

    # Add https:// prefix if missing
    urls = []
    for d in domains:
        if not d.startswith("http"):
            urls.append(f"https://{d}")
        else:
            urls.append(d)

    print(f"Processing {len(urls)} URLs...")

    results = await process_urls(urls, max_concurrent=10, api_key=api_key)

    # Print summary
    success_count = 0
    fail_count = 0
    for r in results:
        if r.get("success"):
            success_count += 1
            print(f"✅  {r['url']} -> {r.get('data', {}).get('pricing', 'N/A')}")
        else:
            fail_count += 1
            print(f"❌  {r['url']} -> {r.get('error', 'Unknown error')}")

    print(f"\nDone! {success_count}/{len(results)} successful")

    save_results(results, OUTPUT_PATH)


if __name__ == "__main__":
    asyncio.run(main())
