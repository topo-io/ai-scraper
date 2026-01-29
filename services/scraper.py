import asyncio
import os
import re

import httpx
from bs4 import BeautifulSoup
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


SYSTEM_PROMPT = """You are a data extraction assistant. Given the text content of a company's website, extract the following information:
- company_name: The name of the company
- company_description: A brief description of what the company does (1-3 sentences)
- business_type: The business model (e.g. B2B, B2C, B2B2C, Marketplace, SaaS, etc.)
- pricing: Pricing information if available, otherwise "Not available"

Be concise and factual. Only use information present in the provided text."""

MAX_TEXT_LENGTH = 8000


class ScraperService:
    def __init__(self, concurrency: int = 20):
        self.client = httpx.AsyncClient(
            timeout=15,
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (compatible; AIScraper/1.0)",
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "en-US,en;q=0.9,fr;q=0.8",
            },
        )
        self.openai = AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))
        self.semaphore = asyncio.Semaphore(concurrency)

    async def close(self):
        await self.client.aclose()

    async def fetch_html(self, url: str) -> str:
        if not url.startswith("http"):
            url = f"https://{url}"
        response = await self.client.get(url)
        response.raise_for_status()
        return response.text

    def extract_text(self, html: str) -> str:
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "noscript", "svg", "img"]):
            tag.decompose()
        text = soup.get_text(separator=" ", strip=True)
        text = re.sub(r"\s+", " ", text)
        return text[:MAX_TEXT_LENGTH]

    async def extract_with_llm(self, url: str, text: str) -> ScrapingData:
        response = await self.openai.beta.chat.completions.parse(
            model="gpt-4.1-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"URL: {url}\n\nPage content:\n{text}"},
            ],
            response_format=ScrapingData,
            temperature=0,
        )
        result = response.choices[0].message.parsed
        if result is None:
            raise ValueError("LLM returned empty parsed response")
        return result

    async def scrape_url(self, url: str) -> ScrapingResult:
        async with self.semaphore:
            try:
                html = await self.fetch_html(url)
                text = self.extract_text(html)
                if len(text.strip()) < 50:
                    return ScrapingResult(url=url, success=False, error="Page has insufficient text content")
                data = await self.extract_with_llm(url, text)
                return ScrapingResult(url=url, success=True, data=data)
            except httpx.HTTPStatusError as e:
                return ScrapingResult(url=url, success=False, error=f"HTTP {e.response.status_code}")
            except httpx.TimeoutException:
                return ScrapingResult(url=url, success=False, error="Timeout")
            except httpx.ConnectError:
                return ScrapingResult(url=url, success=False, error="Connection failed")
            except Exception as e:
                return ScrapingResult(url=url, success=False, error=str(e)[:200])
