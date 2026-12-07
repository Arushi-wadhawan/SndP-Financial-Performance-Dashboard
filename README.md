# S&P 500 Financial Performance Dashboard

A Python + SQLite pipeline that cleans trailing-twelve-month (TTM) fundamentals for 496 S&P 500 companies, runs SQL screens on them, and feeds an interactive, dependency-free HTML dashboard.

![Dashboard (desktop)](results/dashboard-desktop.png)

---

## What it does

1. **Cleans raw financial text into numbers** (`process_financials.py`)
   - Parses values such as `$1.2B`, `350.4M`, `(3.4%)` and `N/A` into numeric fields
   - Handles `K / M / B / T` unit suffixes, negatives written in parentheses, `$`, `,` and `%` symbols, and missing values
   - Sanitises column names and loads everything into a SQLite table (`companies`) that keeps both the original text and the parsed numbers
2. **Runs SQL screens** and exports each result to `results/` as CSV
3. **Builds the dashboard data** (`build_dashboard_data.py`)
   - Reads the database, assigns each company a market-cap bucket and a net-margin tier
   - Writes `dashboard-data.js`, which `dashboard.html` loads directly, with no server or build step needed

## Dashboard features

- KPI cards: total revenue, total income, average net margin, average revenue growth
- Filters: market-cap bucket, net-margin tier, profitability
- Leader charts: revenue, market capitalisation, net margin, quarterly YoY revenue growth
- Net-margin distribution by tier
- Market value versus revenue scatter plot
- Focus-list table of top companies with market cap, revenue, income, margin and growth
- Responsive layout for desktop and mobile, written in plain HTML, CSS and JavaScript with no chart library

## Results

From `results/01_overall_summary.csv`:

| Metric | Value |
| --- | --: |
| Companies | 496 |
| Combined TTM revenue | $15.71T |
| Combined TTM net income | $1.54T |
| Average net margin (simple average across companies) | 13.93% |
| Average quarterly YoY revenue growth (simple average) | 13.03% |

The averages weight every company equally. The aggregate margin, total income divided by total revenue, is about 9.8%, because the largest companies by revenue tend to have thinner margins.

| Output file | Contents |
| --- | --- |
| `01_overall_summary.csv` | Company count, totals, average margin and growth |
| `02_top_10_by_revenue.csv` | Largest companies by TTM revenue |
| `03_top_10_by_market_cap.csv` | Largest companies by market capitalisation |
| `04_top_10_by_margin.csv` | Highest TTM net profit margins |
| `05_top_10_by_growth.csv` | Fastest quarterly YoY revenue growth |
| `06_net_margin_tiers.csv` | Number of companies in each net-margin tier |

## Data

[Financial performance of companies from S&P 500](https://www.kaggle.com/datasets/ilyaryabov/financial-performance-of-companies-from-sp500) (Kaggle). The raw archive is included as `financial-performance-of-companies-from-sp500.zip`, and the extracted file is `dataset/snp500_companies_description.csv`.

## How to run

Only the Python 3 standard library is required (`csv`, `re`, `sqlite3`, `json`, `pathlib`).

```bash
# 1. Clean the data, build financial.db and export the SQL results to results/
python process_financials.py

# 2. Generate dashboard-data.js from the database
python build_dashboard_data.py

# 3. Open the dashboard in a browser
open dashboard.html        # macOS
start dashboard.html       # Windows
xdg-open dashboard.html    # Linux
```

## Project structure

```
.
├── dataset/
│   └── snp500_companies_description.csv   # raw Kaggle data
├── results/                               # SQL outputs and dashboard screenshots
├── process_financials.py                  # cleaning, SQLite load, SQL exports
├── build_dashboard_data.py                # database -> dashboard-data.js
├── dashboard-data.js                      # generated data for the dashboard
├── dashboard.html                         # interactive dashboard
├── financial.db                           # generated SQLite database
└── financial-performance-of-companies-from-sp500.zip
```

## Limitations

- **Single snapshot:** the data is one point in time (TTM figures), so the dashboard compares companies cross-sectionally and does not show trends over time.
- **Unweighted averages:** headline averages weight each company equally, as noted above.
- **Source data quality:** values are taken from the Kaggle dataset as published. Unparseable entries are stored as missing, not estimated.
