# Demonstration script (about 5 minutes)

**Situation:** a fraud manager has one reviewer with one hour a day. Which cases come first, and which risk cutoff should the team use?

1. **Overview (1 min).** "We have 24,035 clean transactions worth PKR 335.1 million. The rules flagged 319, about 1.3 percent, worth PKR 17.3 million. 49 are high risk, so we start there."
2. **Refresh (20 sec).** Press Refresh data. "The app reads PostgreSQL again and the time in the sidebar changes."
3. **Analysis (40 sec).** "Online has the highest share flagged, 3.3 percent." Open Customer history. "This customer had a burst of transactions within minutes."
4. **Review Queue (1 min 15 sec).** Open case T010819. "It scores 85. The amount is above our limit, it is 10.5 times the customer's average, the city is new and it was made at 01:50. That is 30 + 30 + 15 + 10." Choose Contact customer, enter your initials and save. "The case moves to Reviewed. Nothing was blocked."
5. **Simulator (1 min 15 sec).** Move the review cutoff from 30 to 15. "Coverage rises from 88 to 97 percent of planted cases, but the work grows from 1.8 to 4.8 cases a day and our capacity is 3. Useful alerts fall from 94 to 38 percent." Point to the recommendation. "The app recommends 20, the lowest cutoff the team can handle."
6. **Decision (30 sec).** "We keep the cutoff between 20 and 30, clear the high risk cases first and add a second reviewer only if we want to go down to 15." Download the queue as CSV.

Before presenting, press **Reset to the default rules** on the Risk Rules page. If someone already reviewed T010819, choose another case from the top of the list.
