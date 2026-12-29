# Business rules and assumptions

## Rules (default values)

| Rule | A transaction matches when | Points |
|---|---|---|
| Large amount | Amount is PKR 250,000 or more | 30 |
| Far above customer average | Amount is at least 5 times the customer's earlier average, with 10 or more earlier transactions | 30 |
| Repeated transaction | The customer pays the same amount to the same merchant within 30 minutes of the previous one | 30 |
| Rapid transactions | It is at least the 5th transaction by the customer within 10 minutes | 35 |
| New city | First time the customer uses that city, with 10 or more earlier transactions | 15 |
| Night time | Made from 00:00 up to 05:00 | 10 |

**Risk score** = sum of the points, limited to 100.

| Score | Level | Suggested action |
|---|---|---|
| 50 or more | High | Review today and contact the customer to verify |
| 30 to 49 | Medium | Review within 2 working days |
| Below 30 | Low | No review needed |

New city and night time are weak signals. Alone or together they score at most 25, so they do not create a case without a stronger signal.

## KPIs

- Flag rate = flagged transactions / all transactions
- Value flagged = total amount of flagged transactions
- Waiting for review = flagged transactions with no recorded decision
- Team capacity = reviewers x hours per day x 60 / minutes per case
- Cases per day = flagged transactions / days in the selected period
- Planted cases found % = planted cases flagged / all planted cases
- Useful alerts % = planted cases flagged / all flagged transactions

## How the best cutoff is chosen

The simulator tests cutoffs from 10 to 100 in steps of 5. It recommends the lowest cutoff whose cases per day fit inside the team capacity. The lowest cutoff covers the most cases, so this gives the widest coverage the team can handle.

## Assumptions and limits

- Points and limits are business judgement. They were not learned from data.
- Only earlier transactions are used to score a transaction.
- The first transaction of a repeated charge and the first four of a rapid burst are not flagged.
- An earlier suspicious amount stays in the customer's average, which can hide a later one.
- We planted the suspicious cases ourselves. Accuracy on real data would be lower.
- Simulator results describe past synthetic data. They are not a forecast.
- A flag asks for a check. It is not proof of fraud.
