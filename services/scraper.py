import asyncio
import os
from typing import Optional

import httpx
from openai import AsyncOpenAI
from pydantic import BaseModel, Field


class ScrapingData(BaseModel):
    company_name: str = Field(description="The name of the company")
    company_description: str = Field(
        description="A brief description of what the company does"
    )
    business_type: str = Field(
        description="The type of business (e.g., B2B, B2C, B2B2C, etc.)"
    )
    pricing: str = Field(
        description="Pricing information if available, or 'Not available' if not found"
    )


class ScrapingResult(BaseModel):
    url: str
    success: bool
    data: ScrapingData | None = None
    error: str | None = None


class ScraperService:
    def __init__(self, api_key: Optional[str] = None, max_concurrent: int = 50):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OpenAI API key is required")

        self.client = AsyncOpenAI(api_key=self.api_key)
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.http_timeout = httpx.Timeout(30.0, connect=10.0)

    async def scrape_url(self, url: str) -> ScrapingResult:
        async with self.semaphore:
            try:
                html_content = await self._fetch_html(url)
                if html_content is None:
                    return ScrapingResult(
                        url=url, success=False, error="Failed to fetch HTML content"
                    )

                data = await self._extract_data_with_llm(html_content)
                return ScrapingResult(url=url, success=True, data=data)

            except Exception as e:
                return ScrapingResult(url=url, success=False, error=str(e))

    async def _fetch_html(self, url: str) -> Optional[str]:
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        try:
            async with httpx.AsyncClient(
                timeout=self.http_timeout,
                follow_redirects=True,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                },
            ) as client:
                response = await client.get(url)
                response.raise_for_status()
                return response.text

        except httpx.TimeoutException:
            return None
        except httpx.HTTPStatusError:
            return None
        except Exception:
            return None

    async def _extract_data_with_llm(self, html_content: str) -> ScrapingData:
        max_chars = 50000
        if len(html_content) > max_chars:
            html_content = html_content[:max_chars]

        try:
            completion = await self.client.beta.chat.completions.parse(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": """You are an expert at extracting company information from HTML content.
Extract the company name, description, business type, and pricing information.
If you cannot find pricing information, respond with "Not available".
Be concise and accurate.""",
                    },
                    {"role": "user", "content": f"Extract information from:\n\n{html_content}"},
                ],
                response_format=ScrapingData,
            )

            return completion.choices[0].message.parsed

        except Exception as e:
            raise Exception(f"LLM extraction failed: {str(e)}")
