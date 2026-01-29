# AI Scraper - Usage Guide

## Setup

1. Install dependencies using uv:
```bash
uv sync
```

2. Set your OpenAI API key:
```bash
export OPENAI_API_KEY='your-api-key-here'
```

## Running the Scraper

To run the scraper on all domains in `data/domains.csv`:

```bash
uv run python main.py
```

To limit the number of domains (for testing):
```python
# Edit main.py and change:
IMPORT_LIMIT = 50  # Process only first 50 domains
```

## Configuration

The scraper can be configured by modifying constants in `main.py`:

- `IMPORT_LIMIT`: Number of URLs to process (set to `None` for all)
- `DOMAIN_LIST_PATH`: Path to the CSV file containing domains
- `OUTPUT_DIR`: Directory where results will be saved

In `services/scraper.py`:
- `max_concurrent`: Maximum concurrent requests (default: 50)
- `http_timeout`: Timeout for HTTP requests (default: 30s)
- `max_chars`: Maximum HTML characters to send to LLM (default: 50,000)

## Output

The scraper generates:

1. **Console output**: Real-time progress with success/failure indicators
2. **Summary statistics**: Success rate, processing speed, quality metrics
3. **JSON file**: Complete results saved to `data/results/results_YYYYMMDD_HHMMSS.json`

### Output Format

Each result in the JSON file contains:

```json
{
  "url": "https://example.com",
  "success": true,
  "data": {
    "company_name": "Example Company",
    "company_description": "Description...",
    "business_type": "B2B",
    "pricing": "$99/month"
  },
  "quality": {
    "score": 0.95,
    "has_company_name": true,
    "has_description": true,
    "has_business_type": true,
    "has_pricing": true,
    "description_length": 150,
    "is_high_quality": true
  }
}
```

Or for failed requests:

```json
{
  "url": "https://example.com",
  "success": false,
  "error": "Failed to fetch HTML content"
}
```

## Quality Metrics

The scraper evaluates data quality with the following criteria:

- **Company Name** (30% weight): Valid company name present
- **Description** (30-50% weight): Valid description with bonus for length
- **Business Type** (15% weight): Valid business type identified
- **Pricing** (25% weight): Pricing information available

Results with a quality score ≥ 0.75 are considered "high quality".

## Performance

- The scraper uses async I/O to maximize throughput
- Default: 50 concurrent requests (configurable)
- Expected rate: ~3000 requests/minute (limited by OpenAI API)
- Processing 1000 URLs takes approximately 20-30 seconds

## Error Handling

The scraper handles various errors:

- Network timeouts and connection errors
- HTTP status errors (404, 500, etc.)
- Invalid or malformed URLs
- LLM API errors and rate limits
- HTML parsing issues

All errors are logged with specific error messages in the results.
