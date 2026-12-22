# AI judgment | Zippto Night Owl

ChatGPT assisted with the cleaning SQL, dashboard, experiment analysis, tests, and draft report. Automated checks ran on the supplied v1.1 archive. These checks do not establish agreement with a private answer key.

## Where the AI was wrong

An early summary reported 14.86% lift. The SQL output rounded to four decimal places was 14.8550%, which is unsafe to round a second time. Using the original counts, 100 × ((15,754 / 21,098) / (13,589 / 20,902) − 1) yields just under 14.855%. The dashboard uses unrounded rates and displays 14.85%. Keep full precision until presentation.

The first chat test also failed after the navigation redesign. It opened the page directly without establishing the app entrypoint. The corrected test opens app.py, switches to the chat page and checks the Hyderabad night, Mumbai night and Mumbai day responses in sequence.

## Verification and limits

- Raw IDs give 3,702 repeated rows. Exact whole-row matching catches only 1,133. Normalize city and timestamp before comparing analytical records.
- The fixed cost check uses 16 × 56 × ₹2,300 = ₹2,060,800. The current data has no empty enabled store-nights. The SQL still counts all scheduled nights.
- Compare the night dashboard against Q6 and Q8. Expect −₹21.52 and 85.72%.
- Include all 42,000 assigned users. Randomization tests the delivery fee waiver only. A high repeat rate cannot establish habit formation.
- The local chat uses text similarity and fixed SQL. Check the interpreted scope and query. Unsupported wording can select the wrong metric.
