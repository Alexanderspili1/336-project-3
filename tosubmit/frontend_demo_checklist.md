# Extra-credit frontend demo

The existing `demo.mp4` is the user's core-project demo. It does not show the browser frontend. To document the extra-credit features, record a separate clip as `tosubmit/frontend-demo.mp4` after verifying the UI against ILAB.

## Before recording

1. Complete SSH host-key verification and confirm the ILAB account can run `ilab_script.py`.
2. From the repository root, build the local frontend:

   ```powershell
   Set-Location .\tosubmit\frontend
   npm ci
   npm run build
   Set-Location ..\..
   ```

3. Start the frontend backend:

   ```powershell
   python .\tosubmit\web_app.py
   ```

4. Enter the ILAB host, username, and password in the terminal. The password prompt is hidden. Wait until the server prints `http://127.0.0.1:8000`.
5. Start screen recording only after the server is ready, so no credentials or credential prompts appear in the video. Open the printed local URL.

## Show these behaviors

1. Ask: `How many applications had a loan amount greater than the applicant's income?`
2. Show the live table and natural-language answer, then click a column heading to sort it.
3. Submit a second question without restarting: `What was the average applicant income for owner-occupied applications?`
4. Open **Debug details** and show the separate original question, generated SQL, database result, and LLM answer sections.
5. Submit the denial-reason question and show its live table and answer. Keep the table visible and legible; horizontally scroll if needed.
6. End the recording with the UI still open, then stop the server with Ctrl+C after recording.

Use the results returned in the live session. Do not hard-code or edit values into the video, and do not show passwords, SSH prompts, model paths containing private information, or other credentials. If ILAB is unavailable, do not present mocked results as live database results; report the blocker instead.
