import pytest
from app.main import CATALOG, plan

@pytest.mark.parametrize(("question", "expected"), [
    ("monthly revenue", "monthly_revenue"),
    ("revenue by region", "revenue_by_region"),
    ("top products", "top_products"),
    ("customer segments", "customer_segments"),
    ("total revenue", "total_revenue"),
])
def test_supported_intents(question, expected):
    assert plan(question)[0] == expected

def test_unsupported_question_is_rejected():
    with pytest.raises(ValueError):
        plan("DROP TABLE users")

def test_catalog_is_reviewed_select_only():
    assert len(CATALOG) == 5
    assert all(sql.lstrip().upper().startswith("SELECT") for _, sql in CATALOG.values())
