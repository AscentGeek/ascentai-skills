# Before and after a campaign

Read this when asked about change before and after an event such as a campaign, collaboration or broadcast.

When asked about change after a campaign, collaboration or broadcast, put the month it ran, the 3 months before it, and the same month a year earlier side by side. Split the answer into "observed facts / interpretation / what this data cannot tell".

When you are given event dates, first show a table converted to months. The data is monthly only, so write "launch month (September)" rather than "the effect after September 22". If that month's value is not in yet, write that judgement is on hold ("판단 유보"). If several events overlap, do not split the contribution of a single event. Open the answer with three parts: "confirmed changes / changes that cannot be judged yet / sentences usable in a report".

## Calculation (when code can run)

Give `scripts/compare.py` `--baseline <the 3 months before, YYYY-MM:YYYY-MM> --months <the month it ran,the months after>` and, for each comparison month, the change against the baseline average · the previous month · the same month a year earlier comes out for Google / Naver / total each, and seasonality can be seen as the same month of past years ÷ the same baseline period. If a comparison month's value is not in the response yet, the result says "판단 유보" (judgement on hold). If code cannot run, build the same table yourself.
