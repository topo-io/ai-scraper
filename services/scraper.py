import asyncio
import os
import re
from typing import Optional

import httpx
from openai import AsyncOpenAI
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


class ScraperService:
    def __init__(self):
        # Initialize OpenAI client
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable is not set")

        self.openai_client = AsyncOpenAI(api_key=api_key)
        self.http_client = httpx.AsyncClient(
            timeout=30.0,
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            }
        )
        # Rate limiting: max 3000 requests per minute = 50 per second
        # To be safe, we'll use a semaphore to limit concurrent requests
        self.semaphore = asyncio.Semaphore(30)

    async def close(self):
        """Close the HTTP client"""
        await self.http_client.aclose()

    def _clean_html(self, html: str) -> str:
        """Remove scripts, styles and extra whitespace from HTML"""
        # Remove script and style tags
        html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)
        # Remove HTML tags
        html = re.sub(r'<[^>]+>', ' ', html)
        # Replace multiple whitespace with single space
        html = re.sub(r'\s+', ' ', html)
        # Limit to first 8000 characters to avoid token limits
        return html.strip()[:8000]

    async def _fetch_html(self, url: str) -> tuple[bool, Optional[str], Optional[str]]:
        """
        Fetch HTML content from a URL
        Returns: (success, html_content, error_message)
        """
        try:
            # Ensure URL has a scheme
            if not url.startswith(('http://', 'https://')):
                url = f"https://{url}"

            response = await self.http_client.get(url)
            response.raise_for_status()

            return True, response.text, None

        except httpx.TimeoutException:
            return False, None, "Request timeout"
        except httpx.HTTPStatusError as e:
            return False, None, f"HTTP error {e.response.status_code}"
        except httpx.RequestError as e:
            return False, None, f"Request error: {str(e)}"
        except Exception as e:
            return False, None, f"Unexpected error: {str(e)}"

    async def _extract_with_openai(self, text: str, url: str) -> tuple[bool, Optional[ScrapingData], Optional[str]]:
        """
        Extract structured data using OpenAI API
        Returns: (success, data, error_message)
        """
        try:
            completion = await self.openai_client.beta.chat.completions.parse(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": """You are an expert at extracting company information from web pages.
Extract the following information:
- company_name: The name of the company
- company_description: A brief description of what the company does (1-2 sentences)
- business_type: B2B, B2C, or B2B2C
- pricing: Pricing information if available, otherwise "Not specified"

If information is not found, make a reasonable inference based on the content, or use "Not specified"."""
                    },
                    {
                        "role": "user",
                        "content": f"Extract company information from this webpage content:\n\n{text}"
                    }
                ],
                response_format=ScrapingData,
            )

            data = completion.choices[0].message.parsed
            return True, data, None

        except Exception as e:
            return False, None, f"OpenAI API error: {str(e)}"

    async def scrape_url(self, url: str) -> ScrapingResult:
        """
        Scrape a single URL and extract structured data
        """
        async with self.semaphore:
            # Fetch HTML
            success, html, error = await self._fetch_html(url)
            if not success:
                return ScrapingResult(url=url, success=False, error=error)

            # Clean HTML
            cleaned_text = self._clean_html(html)
            if not cleaned_text:
                return ScrapingResult(url=url, success=False, error="No text content found")

            # Extract data with OpenAI
            success, data, error = await self._extract_with_openai(cleaned_text, url)
            if not success:
                return ScrapingResult(url=url, success=False, error=error)

            # Add a small delay to respect rate limits
            await asyncio.sleep(0.02)  # 50 requests per second max

            return ScrapingResult(url=url, success=True, data=data)

    async def scrape_urls(self, urls: list[str]) -> list[ScrapingResult]:
        """
        Scrape multiple URLs concurrently
        """
        tasks = [self.scrape_url(url) for url in urls]
        results = await asyncio.gather(*tasks)
        return list(results)
