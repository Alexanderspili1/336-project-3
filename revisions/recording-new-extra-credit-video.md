# Recording the replacement extra-credit video

The previous extra-credit clip showed NULL loan amounts for a “highest loan” question. Do not submit that clip. After verifying the fixed prompt and live results, save the replacement as `realtosubmit/extracreditdemo.mp4`.

## Get the frontend ready

1. Make sure the course-provided ILAB account can access the assigned database. On ILAB, `PGDATABASE` must be the course-assigned database name; `ais113` is the schema name used by the query (`ais113.preliminary`), not necessarily the database name.
2. Verify the ILAB SSH host key through a trusted Rutgers source. From the repository root, copy the updated runner to ILAB:

   ```powershell
   scp .\tosubmit\ilab_script.py <NetID>@ilab.cs.rutgers.edu:~/ilab_script.py
   ```

3. Use Python 3.11 and install the Windows CUDA requirements (or `requirements.txt` for a CPU-only setup):

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r .\tosubmit\requirements-windows-cuda.txt
   ```

   Ensure the Qwen GGUF model is present at the default path in the README, or set `QWEN_GGUF_PATH` in this PowerShell session to its local path. Model weights are not part of the submission.

4. Build the production frontend from the repository root:

   ```powershell
   Set-Location .\tosubmit\frontend
   npm ci
   npm run build
   Set-Location ..\..
   ```

5. Start the local web app:

   ```powershell
   python .\tosubmit\web_app.py
   ```

   Enter the ILAB hostname and NetID in the terminal, then enter the password at the hidden prompt. Wait until the terminal prints `http://127.0.0.1:8000`, then open that address in the browser. Confirm a query works before recording. Keep the terminal and credential prompts off-screen once the app is ready.

## Record on Windows

Install an FFmpeg build that includes the Windows `gdigrab` input and confirm `ffmpeg -version` works. In a second PowerShell window at the repository root, start desktop recording with:

```powershell
ffmpeg -f gdigrab -framerate 30 -i desktop -c:v libx264 -preset veryfast -crf 23 -pix_fmt yuv420p -an -y .\realtosubmit\extracreditdemo.mp4
```

This captures the whole desktop without audio. Keep unrelated windows closed, maximize the browser, and do not show credentials or private notifications. Press `q` in the FFmpeg window to finish and finalize the MP4. Windows Game Bar is an alternative: press **Win+Alt+R** to start/stop a screen recording.

## Prompts and actions to show

Use the live app and let each query finish before moving on:

1. `How many applications had a loan amount greater than the applicant's income?`
2. `What was the average applicant income for owner-occupied applications?`
3. `What was the most common denial reason?`
4. `List the 25 applications with the largest non-NULL loan amounts, from largest to smallest. Show sequence number, county, loan type, and loan amount.`

For the highest-loan question, show the results table and open **Debug details**. Verify the generated SQL filters `loan_amount_000s IS NOT NULL`, orders it descending, and uses `LIMIT 25`; the table should have no NULL loan amounts. Click a result column heading to demonstrate sorting, and submit at least one other question without restarting the app. Use only results returned live from ILAB; do not edit or fabricate output. If a query fails or returns NULL loan amounts, stop and resolve it before recording a final clip.
