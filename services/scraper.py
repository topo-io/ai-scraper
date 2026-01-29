import asyncio
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel


class ScrapingData(BaseModel):
    company_name: str
    company_description: str
    business_type: str
    pricing: str


class ScrapingResult(BaseModel):
    url: str
    success: bool
    data: ScrapingData | None = None
    error: str | None = None


# ===== Constants =====
DEFAULT_TIMEOUT = 15
MAX_RETRIES = 3
PRICING_KEYWORDS = ["pricing", "plans", "tarif", "price", "cost", "subscribe"]


class ScraperService:
    def __init__(self, max_concurrent=10, timeout=DEFAULT_TIMEOUT):
        self.max_concurrent = max_concurrent
        self.timeout = timeout
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.client = None
        self._stats = {"success": 0, "failed": 0, "total": 0}

    async def _get_client(self):
        if self.client is None:
            self.client = httpx.AsyncClient(
                timeout=self.timeout,
                follow_redirects=True,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                },
            )
        return self.client

    async def close(self):
        if self.client:
            await self.client.aclose()

    async def _fetch_page(self, url: str, retry=0) -> Tuple[str, int]:
        """Fetch a page and return the content and status code."""
        client = await self._get_client()
        try:
            resp = await client.get(url)
            return (resp.text, resp.status_code)
        except Exception as e:
            if retry < MAX_RETRIES:
                await asyncio.sleep(2 ** retry)
                return await self._fetch_page(url, retry + 1)
            else:
                raise Exception(f"Failed to fetch {url} after {MAX_RETRIES} retries: {str(e)}")

    def _extract_text(self, html_content: str) -> str:
        """Extract text from HTML content."""
        soup = BeautifulSoup(html_content, "html.parser")

        # Remove script and style elements
        for element in soup(["script", "style", "nav", "footer", "header"]):
            element.decompose()

        text = soup.get_text(separator="\n")

        # Clean up the text
        lines = []
        for line in text.splitlines():
            stripped = line.strip()
            if stripped:
                lines.append(stripped)

        return "\n".join(lines)

    def _extract_links(self, html_content: str, base_url: str) -> list:
        """Extract all links from the page."""
        soup = BeautifulSoup(html_content, "html.parser")
        links = []
        for a in soup.find_all("a", href=True):
            href = a["href"]
            # Handle relative URLs
            if href.startswith("/"):
                href = base_url.rstrip("/") + href
            elif not href.startswith("http"):
                href = base_url.rstrip("/") + "/" + href
            links.append(href)
        return links

    def _find_pricing_url(self, links, base_url) -> Optional[str]:
        """Try to find a pricing page URL from the links."""
        for link in links:
            for kw in PRICING_KEYWORDS:
                if kw in link.lower():
                    return link
        return None

    async def _fetch_and_extract(self, url: str) -> Dict[str, Any]:
        """Fetch a page and extract text + links. Returns a dict with the results."""
        result = {}
        try:
            html, status = await self._fetch_page(url)
            if status >= 400:
                result["error"] = f"HTTP {status}"
                result["ok"] = False
                return result

            text = self._extract_text(html)
            links = self._extract_links(html, url)
            pricing_url = self._find_pricing_url(links, url)

            result["text"] = text
            result["links"] = links
            result["pricing_url"] = pricing_url
            result["ok"] = True

            # If we found a pricing page, fetch that too
            if pricing_url:
                try:
                    pricing_html, pricing_status = await self._fetch_page(pricing_url)
                    if pricing_status < 400:
                        pricing_text = self._extract_text(pricing_html)
                        result["pricing_text"] = pricing_text
                except:
                    # Pricing page fetch failed, that's ok
                    pass

        except Exception as e:
            result["error"] = str(e)
            result["ok"] = False

        return result

    async def scrape_url(self, url: str) -> ScrapingResult:
        async with self.semaphore:
            try:
                data = await self._fetch_and_extract(url)

                if not data.get("ok"):
                    self._stats["failed"] += 1
                    self._stats["total"] += 1
                    return ScrapingResult(
                        url=url,
                        success=False,
                        error=data.get("error", "Unknown error"),
                    )

                text = data.get("text", "")
                pricing_text = data.get("pricing_text", "")

                self._stats["success"] += 1
                self._stats["total"] += 1

                return {
                    "url": url,
                    "text": text,
                    "pricing_text": pricing_text,
                    "links": data.get("links", []),
                }

            except Exception as e:
                self._stats["failed"] += 1
                self._stats["total"] += 1
                return ScrapingResult(
                    url=url,
                    success=False,
                    error=f"Unexpected error: {str(e)}",
                )

    async def process_batch(self, urls: List[str]) -> List:
        """Process a batch of URLs concurrently."""
        tasks = []
        for url in urls:
            tasks.append(self.scrape_url(url))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        processed = []
        for i, r in enumerate(results):
            if isinstance(r, Exception):
                processed.append(
                    ScrapingResult(url=urls[i], success=False, error=str(r))
                )
            else:
                processed.append(r)

        return processed

    def get_stats(self):
        return self._stats
