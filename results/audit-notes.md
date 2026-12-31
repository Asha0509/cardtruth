# Audit of 40 graded answers (2026-12-31)

Reviewer: Claude (AI assistant), reading each answer in full against the figure the grader read and the bank's figure.
Not a human review; a person should spot-check this sheet (`audit.csv`) before the numbers are quoted as final.

- 39 of 40 readings match the answer text after one fix.
- Bug found and fixed: points rates were compared with an absolute floor of 0.005, so "1 point per ₹100" counted as equal to
  the bank's "1 per ₹200" (row 2, HDFC Freedom). Now compared per ₹100; test added (`test_compare`).
- Accepted as rounding (1% tolerance): 3.5% vs the bank's 3.49% (AU SPONT), ₹2,500 vs ₹2,499 (YES Reserve).
- Arguable: row 25, "1 point per ₹10" for a card the bank lists as 1% cashback is counted as "no clear answer", not wrong.
- Checked against the bank's own page: IDFC FIRST Select forex markup is 0% (snapshot text: "0% forex markup on international transactions").
- Earlier in the day a grader fault made Nemotron return empty readings (it spent all tokens thinking); those were thrown away,
  thinking is now off for grading, and an unread item now stops the run instead of counting as "no answer".
