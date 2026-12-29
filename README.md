# Financial Fraud Monitoring System

A Streamlit application that reads transactions from a SQL database, scores them with clear business rules and gives a manager a prioritised list to review.

**All data is synthetic.** No real customer or transaction is used. The app never blocks a transaction. A person makes every decision.

Business Analytics, BIA Section B. Group: Ali Sayam, Aliyaan Hussain and Taha Tahir.

**Live app:** https://bd5mpzfcn8rit5xagvhmrp.streamlit.app/

![Overview page](overview.png)

## What it does

| Page | What a manager gets |
|---|---|
| Overview | Main KPIs, filters, trend and the next actions to take |
| Transaction Analysis | Where risk appears and what one customer has done before, with a searchable list |
| Review Queue | Riskiest cases first with reasons in plain words. A form records the decision |
| What-If Simulator | Workload and coverage under different limits, plus the best cutoff for the team |
| Risk Rules | Every limit and point value can be changed |
| Data and Assumptions | Data checks with every excluded row, and the assumptions |

Results can be downloaded as CSV. The Refresh button reads the database again and the sidebar shows the last successful refresh.

## Set up online

1. Create a free PostgreSQL database, for example at neon.com, and copy its connection string.
2. Put these files in a GitHub repository. `app.py` must be at the top level.
3. At share.streamlit.io choose **Create app**, select the repository and set the main file to `app.py`.
4. Open **Advanced settings** and paste this into Secrets, with your own string:
   ```toml
   DATABASE_URL = "postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require"
   ```
5. Deploy, open the app and press **Load synthetic data** once.

## Run on your computer

Needs Python 3.11 or newer.

```bash
pip install -r requirements.txt
streamlit run app.py
```

Without a `DATABASE_URL` the app opens in practice mode with a local SQLite file. To use PostgreSQL locally, copy `secrets.toml.example` to `.streamlit/secrets.toml` and fill it in. That file is in `.gitignore`. Never upload it.

## Tests

```bash
pip install pytest
python -m pytest
```

The tests cover each rule at its limit, data cleaning, bad rule settings, empty data and saving to the database. Set `TEST_DATABASE_URL` to an empty database to run the round trip there.

## Documents

- [Data source](DATA_SOURCE.md)
- [Business rules and assumptions](BUSINESS_RULES.md)
- [Demonstration script](DEMO_SCRIPT.md)

## Structure

```
app.py               start page with navigation and refresh
overview.py, analysis.py, review_queue.py, simulator.py, rule_settings.py, data_quality.py
                     one file per page
db.py                connection, tables, reads and writes
synthetic.py         builds the synthetic data
clean.py             validation
rules.py             risk rules, scores, KPIs and cutoff choice
state.py             filters and chart style shared by all pages
seed_database.py     optional command line loader
test_app.py          automated tests
```

## Security

- The connection string is kept in Streamlit secrets or an environment variable.
- Customers are codes only, with no names or contact details.
- The app writes only to `review_decisions`.
- The app has no login, so anyone with the link can record a review. A real deployment would need user accounts.

Built with AI assistance (Claude) and reviewed by the group.
