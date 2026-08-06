import csv
import re
import sqlite3
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
SOURCE_CSV = BASE_DIR / "dataset" / "snp500_companies_description.csv"
DB_PATH = BASE_DIR / "financial.db"
RESULTS_DIR = BASE_DIR / "results"

MONEY_COLUMNS = {
    "Market capitalization": "market_cap_num",
    "Income (ttm)": "income_num",
    "Revenue (ttm)": "revenue_num",
}

PERCENT_COLUMNS = {
    "Net Profit Margin (ttm)": "margin_num",
    "Quarterly revenue growth (YoY)": "growth_num",
}


def sanitize_identifier(name):
    clean = re.sub(r"[^0-9A-Za-z]+", "_", name.strip().lower()).strip("_")
    return clean or "column"


def unique_names(names):
    seen = {}
    output = []
    for name in names:
        base = sanitize_identifier(name)
        count = seen.get(base, 0)
        seen[base] = count + 1
        output.append(base if count == 0 else f"{base}_{count + 1}")
    return output


def parse_scaled_number(value):
    if value is None:
        return None

    text = str(value).strip()
    if not text or text in {"-", "N/A", "NA", "nan"}:
        return None

    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1].strip()

    text = text.replace("$", "").replace(",", "").replace("%", "").strip()
    multiplier = 1.0
    if text and text[-1].upper() in {"K", "M", "B", "T"}:
        suffix = text[-1].upper()
        multiplier = {"K": 1_000.0, "M": 1_000_000.0, "B": 1_000_000_000.0, "T": 1_000_000_000_000.0}[suffix]
        text = text[:-1].strip()

    try:
        number = float(text) * multiplier
    except ValueError:
        return None

    return -number if negative else number


def quote_identifier(name):
    return '"' + name.replace('"', '""') + '"'


def read_source_rows():
    with SOURCE_CSV.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames, list(reader)


def load_database(headers, rows, db_path):
    sanitized = unique_names(headers)
    field_map = dict(zip(headers, sanitized))
    numeric_columns = list(MONEY_COLUMNS.values()) + list(PERCENT_COLUMNS.values())

    if db_path.exists():
        db_path.unlink()

    with sqlite3.connect(db_path) as conn:
        conn.execute("DROP TABLE IF EXISTS companies")

        column_defs = [f"{quote_identifier(name)} TEXT" for name in sanitized]
        column_defs.extend(f"{quote_identifier(name)} REAL" for name in numeric_columns)
        conn.execute(f"CREATE TABLE companies ({', '.join(column_defs)})")

        insert_columns = sanitized + numeric_columns
        placeholders = ", ".join("?" for _ in insert_columns)
        quoted_columns = ", ".join(quote_identifier(name) for name in insert_columns)
        insert_sql = f"INSERT INTO companies ({quoted_columns}) VALUES ({placeholders})"

        records = []
        for row in rows:
            record = [row.get(header) for header in headers]
            record.extend(parse_scaled_number(row.get(source_col)) for source_col in MONEY_COLUMNS)
            record.extend(parse_scaled_number(row.get(source_col)) for source_col in PERCENT_COLUMNS)
            records.append(record)

        conn.executemany(insert_sql, records)
        conn.commit()

    return field_map


def write_query_csv(conn, sql, output_path):
    cursor = conn.execute(sql)
    rows = cursor.fetchall()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow([description[0] for description in cursor.description])
        writer.writerows(rows)


def export_results(db_path, results_dir):
    queries = {
        "01_overall_summary.csv": """
            SELECT
                COUNT(*) AS company_count,
                ROUND(SUM(revenue_num), 2) AS total_revenue,
                ROUND(SUM(income_num), 2) AS total_income,
                ROUND(AVG(margin_num), 4) AS avg_margin_pct,
                ROUND(AVG(growth_num), 4) AS avg_growth_pct
            FROM companies
        """,
        "02_top_10_by_revenue.csv": """
            SELECT
                company AS ticker,
                revenue_ttm AS revenue,
                ROUND(revenue_num, 2) AS revenue_num,
                income_ttm AS income,
                ROUND(income_num, 2) AS income_num,
                net_profit_margin_ttm AS net_margin,
                ROUND(margin_num, 4) AS margin_num
            FROM companies
            WHERE revenue_num IS NOT NULL
            ORDER BY revenue_num DESC
            LIMIT 10
        """,
        "03_top_10_by_market_cap.csv": """
            SELECT
                company AS ticker,
                market_capitalization AS market_capitalization,
                ROUND(market_cap_num, 2) AS market_cap_num,
                revenue_ttm AS revenue,
                ROUND(revenue_num, 2) AS revenue_num,
                income_ttm AS income,
                ROUND(income_num, 2) AS income_num
            FROM companies
            WHERE market_cap_num IS NOT NULL
            ORDER BY market_cap_num DESC
            LIMIT 10
        """,
        "04_top_10_by_margin.csv": """
            SELECT
                company AS ticker,
                net_profit_margin_ttm AS net_margin,
                ROUND(margin_num, 4) AS margin_num,
                revenue_ttm AS revenue,
                ROUND(revenue_num, 2) AS revenue_num,
                income_ttm AS income,
                ROUND(income_num, 2) AS income_num
            FROM companies
            WHERE margin_num IS NOT NULL
            ORDER BY margin_num DESC
            LIMIT 10
        """,
        "05_top_10_by_growth.csv": """
            SELECT
                company AS ticker,
                quarterly_revenue_growth_yoy AS quarterly_revenue_growth_yoy,
                ROUND(growth_num, 4) AS growth_num,
                revenue_ttm AS revenue,
                ROUND(revenue_num, 2) AS revenue_num,
                net_profit_margin_ttm AS net_margin,
                ROUND(margin_num, 4) AS margin_num
            FROM companies
            WHERE growth_num IS NOT NULL
            ORDER BY growth_num DESC
            LIMIT 10
        """,
        "06_net_margin_tiers.csv": """
            SELECT
                CASE
                    WHEN margin_num IS NULL THEN 'Unknown'
                    WHEN margin_num < 0 THEN '< 0%'
                    WHEN margin_num < 5 THEN '0% to <5%'
                    WHEN margin_num < 10 THEN '5% to <10%'
                    WHEN margin_num < 20 THEN '10% to <20%'
                    WHEN margin_num < 30 THEN '20% to <30%'
                    ELSE '>= 30%'
                END AS net_margin_tier,
                COUNT(*) AS company_count
            FROM companies
            GROUP BY
                CASE
                    WHEN margin_num IS NULL THEN 0
                    WHEN margin_num < 0 THEN 1
                    WHEN margin_num < 5 THEN 2
                    WHEN margin_num < 10 THEN 3
                    WHEN margin_num < 20 THEN 4
                    WHEN margin_num < 30 THEN 5
                    ELSE 6
                END,
                net_margin_tier
            ORDER BY
                CASE
                    WHEN margin_num IS NULL THEN 0
                    WHEN margin_num < 0 THEN 1
                    WHEN margin_num < 5 THEN 2
                    WHEN margin_num < 10 THEN 3
                    WHEN margin_num < 20 THEN 4
                    WHEN margin_num < 30 THEN 5
                    ELSE 6
                END
        """,
    }

    with sqlite3.connect(db_path) as conn:
        for filename, sql in queries.items():
            write_query_csv(conn, sql, results_dir / filename)


def main():
    headers, rows = read_source_rows()
    load_database(headers, rows, DB_PATH)
    export_results(DB_PATH, RESULTS_DIR)
    print(f"Loaded {len(rows)} rows into {DB_PATH}")
    print(f"Wrote {len(list(RESULTS_DIR.glob('*.csv')))} CSV files to {RESULTS_DIR}")


if __name__ == "__main__":
    main()
