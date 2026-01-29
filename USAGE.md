# Usage Guide

## Installation

1. Install dependencies using `uv`:
```bash
uv sync
```

## Configuration

1. Copy the `.env.example` file to `.env`:
```bash
cp .env.example .env
```

2. Edit `.env` and add your OpenAI API key:
```
OPENAI_API_KEY=sk-your-actual-api-key-here
```

## Running the Scraper

Execute the main script:
```bash
uv run python main.py
```

The script will:
1. Load URLs from `data/domains.csv`
2. Scrape each URL concurrently (max 30 concurrent requests)
3. Extract company information using GPT-4o Mini
4. Display results in the console
5. Save all results to `data/results.json`

## Configuration Options

Edit `main.py` to adjust:
- `IMPORT_LIMIT`: Number of URLs to process (default: 1000)
- `DOMAIN_LIST_PATH`: Path to the CSV file with domains
- `OUTPUT_PATH`: Path to save results

Edit `services/scraper.py` to adjust:
- `timeout`: HTTP request timeout (default: 30s)
- `semaphore`: Max concurrent requests (default: 30)
- Rate limiting delay (default: 0.02s between requests)

## Output Format

The script generates a JSON file with the following structure for each URL:

### Success case:
```json
{
  "url": "https://example-company.com",
  "success": true,
  "data": {
    "company_name": "Example Company",
    "company_description": "A company specializing in AI solutions...",
    "business_type": "B2B",
    "pricing": "$2000 per user per month"
  },
  "error": null
}
```

### Failure case:
```json
{
  "url": "https://example-company.com",
  "success": false,
  "data": null,
  "error": "Request timeout"
}
```

## Features Implemented

- ✅ Asynchronous HTTP requests with httpx
- ✅ HTML content cleaning (removes scripts, styles, extra whitespace)
- ✅ Structured data extraction using OpenAI SDK
- ✅ Comprehensive error handling (timeout, HTTP errors, request errors)
- ✅ Rate limiting (respects OpenAI's 3000 RPM limit)
- ✅ Concurrent processing with semaphore control
- ✅ JSON output with success/error tracking
- ✅ Progress display and summary statistics

## Notes

- The script processes all URLs concurrently for maximum efficiency
- Rate limiting is implemented to respect OpenAI's API limits
- Failed requests are logged with error messages
- The model used is `gpt-4o-mini` as specified in the requirements
