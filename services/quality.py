from pydantic import BaseModel
from services.scraper import ScrapingData


class QualityMetrics(BaseModel):
    score: float
    has_company_name: bool
    has_description: bool
    has_business_type: bool
    has_pricing: bool
    description_length: int
    is_high_quality: bool


class DataQualityValidator:
    """Validates the quality of scraped data"""

    MIN_DESCRIPTION_LENGTH = 20
    MIN_COMPANY_NAME_LENGTH = 2
    HIGH_QUALITY_THRESHOLD = 0.75

    @classmethod
    def validate(cls, data: ScrapingData) -> QualityMetrics:
        has_company_name = cls._is_valid_field(
            data.company_name, min_length=cls.MIN_COMPANY_NAME_LENGTH
        )
        has_description = cls._is_valid_field(
            data.company_description, min_length=cls.MIN_DESCRIPTION_LENGTH
        )
        has_business_type = cls._is_valid_field(data.business_type, min_length=2)
        has_pricing = cls._is_valid_pricing(data.pricing)

        description_length = len(data.company_description.strip())

        score = cls._calculate_score(
            has_company_name, has_description, has_business_type, has_pricing, description_length
        )

        return QualityMetrics(
            score=score,
            has_company_name=has_company_name,
            has_description=has_description,
            has_business_type=has_business_type,
            has_pricing=has_pricing,
            description_length=description_length,
            is_high_quality=score >= cls.HIGH_QUALITY_THRESHOLD,
        )

    @staticmethod
    def _is_valid_field(field: str, min_length: int = 2) -> bool:
        if not field or not field.strip():
            return False

        field = field.strip().lower()
        invalid_values = [
            "not available",
            "n/a",
            "unknown",
            "none",
            "not found",
            "no information",
        ]

        if field in invalid_values:
            return False

        return len(field) >= min_length

    @staticmethod
    def _is_valid_pricing(pricing: str) -> bool:
        if not pricing or not pricing.strip():
            return False

        pricing_lower = pricing.strip().lower()
        invalid_values = ["not available", "n/a", "unknown", "none", "not found"]

        return pricing_lower not in invalid_values

    @staticmethod
    def _calculate_score(
        has_company_name: bool,
        has_description: bool,
        has_business_type: bool,
        has_pricing: bool,
        description_length: int,
    ) -> float:
        score = 0.0

        if has_company_name:
            score += 0.3

        if has_description:
            score += 0.3
            if description_length > 50:
                score += 0.1
            if description_length > 100:
                score += 0.1

        if has_business_type:
            score += 0.15

        if has_pricing:
            score += 0.25

        return min(score, 1.0)
