# Extra-credit frontend demo

Record a replacement frontend clip as `realtosubmit/extracreditdemo.mp4`; the prior recording showed NULL loan amounts for the highest-loan question and is not included in the submission bundle.

For environment setup, SSH/model requirements, and the Windows screen-recording command, follow the [recording guide](../revisions/recording-new-extra-credit-video.md).

## Show these behaviors

1. Ask: `How many applications had a loan amount greater than the applicant's income?`
2. Show the live table and natural-language answer, then click a column heading to sort it.
3. Submit a second question without restarting: `What was the average applicant income for owner-occupied applications?`
4. Ask: `What was the most common denial reason?`
5. Ask: `Show the 25 applications with the highest non-NULL loan amounts.` Confirm the result is sorted descending and contains no NULL loan amounts.
6. Open **Debug details** and show the original question, generated SQL, database result, and LLM answer for the highest-loan question.

Use the live results returned by ILAB. Do not hard-code or edit values into the video, and do not show passwords or other credentials. If ILAB is unavailable, do not present mocked results as live database results.
