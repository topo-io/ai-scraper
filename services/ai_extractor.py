import json
import os
from typing import Any, Dict, Optional

from openai import AsyncOpenAI

from services.scraper import ScrapingData


SYSTEM_PROMPT = """You are a data extraction assistant. You will be given text content from a company website.
Extract the following information:
- company_name: The name of the company
- company_description: A brief description of what the company does
- business_type: Whether the company is B2B, B2C, or both
- pricing: Any pricing information found (or "Not available" if none found)

Return your response as a JSON object with exactly these fields."""


def _build_user_prompt(text, pricing_text=None):
    prompt = f"Here is the main page content:\n\n{text[:5000]}"
    if pricing_text:
        prompt += f"\n\nHere is the pricing page content:\n\n{pricing_text[:3000]}"
    prompt += "\n\nExtract the company information as JSON."
    return prompt


class AIExtractor:
    def __init__(self, api_key=None, model="gpt-4.1-mini"):
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.model = model
        self.client = AsyncOpenAI(api_key=self.api_key)

    async def extract_data(self, text: str, pricing_text: str = "", url: str = "") -> Dict[str, Any]:
        """Extract structured data from text using the LLM."""
        try:
            user_prompt = _build_user_prompt(text, pricing_text)

            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.0,
            )

            content = response.choices[0].message.content
            if content:
                parsed = json.loads(content)
                # Build the result dict
                result = {
                    "company_name": parsed.get("company_name", "Unknown"),
                    "company_description": parsed.get("company_description", ""),
                    "business_type": parsed.get("business_type", "Unknown"),
                    "pricing": parsed.get("pricing", "Not available"),
                }
                return result
            else:
                return {"error": "Empty response from LLM"}

        except Exception as e:
            print(f"Error extracting data for {url}: {e}")
            return {"error": str(e)}

    def make_scraping_data(self, raw_data: dict) -> Optional[ScrapingData]:
        """Convert raw dict to ScrapingData model."""
        if "error" in raw_data:
            return None
        try:
            return ScrapingData(
                company_name=raw_data["company_name"],
                company_description=raw_data["company_description"],
                business_type=raw_data["business_type"],
                pricing=raw_data["pricing"],
            )
        except Exception:
            return None
