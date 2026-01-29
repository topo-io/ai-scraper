from pydantic import BaseModel

from services.scraper import ScrapingData, ScrapingResult

PLACEHOLDER_VALUES = {
    "n/a", "not available", "unknown", "none", "null", "example",
    "example company", "example description", "example pricing",
    "example business type", "-", "",
}


class QualityScore(BaseModel):
    url: str
    score: float  # 0.0 to 1.0
    issues: list[str]


def validate_result(result: ScrapingResult) -> QualityScore:
    if not result.success or result.data is None:
        return QualityScore(url=result.url, score=0.0, issues=["Scraping failed"])

    issues: list[str] = []
    data: ScrapingData = result.data

    # Check company_name
    if data.company_name.strip().lower() in PLACEHOLDER_VALUES:
        issues.append("company_name is a placeholder")
    elif len(data.company_name.strip()) < 2:
        issues.append("company_name is too short")

    # Check company_description
    desc = data.company_description.strip()
    if desc.lower() in PLACEHOLDER_VALUES:
        issues.append("company_description is a placeholder")
    elif len(desc) < 20:
        issues.append("company_description is too short")

    # Check business_type
    valid_types = {"b2b", "b2c", "b2b2c", "saas", "marketplace", "d2c", "b2g", "c2c", "p2p"}
    bt = data.business_type.strip().lower()
    if bt in PLACEHOLDER_VALUES:
        issues.append("business_type is a placeholder")
    elif bt not in valid_types:
        issues.append(f"business_type '{data.business_type}' is non-standard")

    # Check pricing
    pricing = data.pricing.strip().lower()
    if pricing in PLACEHOLDER_VALUES or pricing == "not available":
        issues.append("pricing info missing")

    # Compute score: each field is worth 0.25
    field_count = 4
    penalty = len([i for i in issues if "placeholder" in i or "too short" in i]) * 0.25
    soft_penalty = len([i for i in issues if "non-standard" in i or "missing" in i]) * 0.125
    score = max(0.0, 1.0 - penalty - soft_penalty)

    return QualityScore(url=result.url, score=round(score, 2), issues=issues)


def print_quality_report(scores: list[QualityScore]):
    total = len(scores)
    if total == 0:
        print("No results to evaluate.")
        return

    avg_score = sum(s.score for s in scores) / total
    perfect = sum(1 for s in scores if s.score == 1.0)
    low = sum(1 for s in scores if s.score < 0.5)

    print(f"\n{'='*50}")
    print("DATA QUALITY REPORT")
    print(f"{'='*50}")
    print(f"Average quality score: {avg_score:.2f}")
    print(f"Perfect scores (1.0):  {perfect}/{total}")
    print(f"Low scores (<0.5):     {low}/{total}")

    # Most common issues
    from collections import Counter
    all_issues = [issue for s in scores for issue in s.issues]
    if all_issues:
        print(f"\nMost common issues:")
        for issue, count in Counter(all_issues).most_common(5):
            print(f"  - {issue}: {count}")
