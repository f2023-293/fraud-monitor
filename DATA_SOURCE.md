# Data source

**Type:** synthetic data in a SQL database. PostgreSQL is the tested database. The code also accepts MySQL.

**How it was made:** `synthetic.py` generates it with a fixed random seed (2026), so the same data is produced every time.

**Period:** 1 July to 27 December 2026, amounts in PKR.

| Table | Rows | Content |
|---|---|---|
| `customers` | 400 | Customer code with customer type and home city |
| `transactions_raw` | 24,225 | ID, customer, time, amount, channel, city and merchant |
| `planted_cases` | 339 | Answer key: which transactions were made suspicious on purpose, and how |
| `review_decisions` | Starts empty | Decisions recorded by reviewers |

**Planted patterns:** unusually large amounts, possible account takeover, repeated charges, rapid bursts and subtle misuse. They start in September so each customer has some normal history first. The risk rules never read the answer key. It is only used in the simulator to show how coverage changes.

**Data problems added on purpose**

| Problem | Rows |
|---|---|
| Duplicate transaction ID | 90 |
| Missing amount | 40 |
| Missing customer ID | 25 |
| Negative amount | 20 |
| Missing date | 15 |
| **Excluded in total** | **190** |

Another 200 rows had untidy text, such as capital letters or extra spaces. They are corrected and kept. This leaves 24,035 usable transactions.
