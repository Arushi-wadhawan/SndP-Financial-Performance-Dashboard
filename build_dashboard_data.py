import json
import sqlite3
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "financial.db"
OUTPUT_PATH = BASE_DIR / "dashboard-data.js"


def market_cap_bucket(value):
    if value is None:
        return "Unknown"
    if value >= 1_000_000_000_000:
        return "Mega $1T+"
    if value >= 200_000_000_000:
        return "Ultra $200B-$1T"
    if value >= 50_000_000_000:
        return "Large $50B-$200B"
    return "Core <$50B"


def margin_tier(value):
    if value is None:
        return "Unknown"
    if value < 0:
        return "< 0%"
    if value < 5:
        return "0% to <5%"
    if value < 10:
        return "5% to <10%"
    if value < 20:
        return "10% to <20%"
    if value < 30:
        return "20% to <30%"
    return ">= 30%"


def rounded(value, digits=2):
    return None if value is None else round(float(value), digits)


def main():
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT
                company AS ticker,
                market_capitalization AS market_cap_text,
                market_cap_num,
                income_ttm AS income_text,
                income_num,
                revenue_ttm AS revenue_text,
                revenue_num,
                net_profit_margin_ttm AS margin_text,
                margin_num,
                quarterly_revenue_growth_yoy AS growth_text,
                growth_num
            FROM companies
            ORDER BY company
            """
        ).fetchall()

    companies = []
    for row in rows:
        record = {
            "ticker": row["ticker"],
            "marketCapText": row["market_cap_text"],
            "marketCap": rounded(row["market_cap_num"]),
            "incomeText": row["income_text"],
            "income": rounded(row["income_num"]),
            "revenueText": row["revenue_text"],
            "revenue": rounded(row["revenue_num"]),
            "marginText": row["margin_text"],
            "margin": rounded(row["margin_num"], 4),
            "growthText": row["growth_text"],
            "growth": rounded(row["growth_num"], 4),
        }
        record["marginTier"] = margin_tier(record["margin"])
        record["marketCapBucket"] = market_cap_bucket(record["marketCap"])
        companies.append(record)

    payload = {
        "source": "https://www.kaggle.com/datasets/ilyaryabov/financial-performance-of-companies-from-sp500",
        "companyCount": len(companies),
        "companies": companies,
        "marginTiers": ["Unknown", "< 0%", "0% to <5%", "5% to <10%", "10% to <20%", "20% to <30%", ">= 30%"],
        "marketCapBuckets": ["All", "Mega $1T+", "Ultra $200B-$1T", "Large $50B-$200B", "Core <$50B"],
    }

    OUTPUT_PATH.write_text(
        "window.FINANCIAL_DASHBOARD_DATA = "
        + json.dumps(payload, separators=(",", ":"), ensure_ascii=True)
        + ";\n",
        encoding="utf-8",
    )
    print(f"Wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
