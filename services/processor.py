import asyncio
import json
from typing import Any, Dict, List

from services.ai_extractor import AIExtractor
from services.scraper import ScraperService, ScrapingData, ScrapingResult


async def process_single_url(scraper, extractor, url) -> ScrapingResult:
    """Process a single URL: scrape + extract."""
    scraped = await scraper.scrape_url(url)

    # scraped can be a dict or a ScrapingResult depending on success
    if isinstance(scraped, dict):
        text = scraped.get("text", "")
        pricing_text = scraped.get("pricing_text", "")

        if not text or len(text.strip()) < 50:
            return ScrapingResult(
                url=url,
                success=False,
                error="Page content too short or empty",
            )

        raw = await extractor.extract_data(text, pricing_text, url)
        data = extractor.make_scraping_data(raw)

        if data:
            return ScrapingResult(url=url, success=True, data=data)
        else:
            return ScrapingResult(
                url=url,
                success=False,
                error=raw.get("error", "Failed to extract data"),
            )
    else:
        # It's a ScrapingResult (failure case)
        return scraped


async def process_urls(urls: List[str], max_concurrent: int = 10, api_key=None) -> List[Dict[str, Any]]:
    """Process a list of URLs and return results as dicts."""
    scraper = ScraperService(max_concurrent=max_concurrent)
    extractor = AIExtractor(api_key=api_key)

    sem = asyncio.Semaphore(max_concurrent)
    results = []

    async def _process(url):
        async with sem:
            return await process_single_url(scraper, extractor, url)

    tasks = [_process(u) for u in urls]
    raw_results = await asyncio.gather(*tasks, return_exceptions=True)

    for i, r in enumerate(raw_results):
        if isinstance(r, Exception):
            results.append({
                "url": urls[i],
                "success": False,
                "error": str(r),
            })
        elif isinstance(r, ScrapingResult):
            results.append(r.model_dump())
        else:
            results.append(r)

    await scraper.close()
    return results


def save_results(results: list, output_path: str):
    """Save results to a JSON file."""
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Results saved to {output_path}")
