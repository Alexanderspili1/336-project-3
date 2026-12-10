# HMDA natural-language database assistant

This submission combines a locally run language model with the course PostgreSQL database. The application validates the model's SQL, sends it to the ILAB query runner over an authenticated Paramiko SSH session, and displays the returned table and a results-grounded explanation.

## Team and contributions

The team collaborated throughout the project rather than assigning exclusive individual roles. Each member contributed jointly to the database and schema investigation, model and application implementation, testing/debugging, and submission documentation.

- Alexander Spiliotopoulos (`ais113`) — shared contribution across the project tasks above.
- Jake Giacone (`jpg258`) — shared contribution across the project tasks above.
- Ashar Zaide (`aaz41`) — shared contribution across the project tasks above.
- Mahdi Bandali (`mfb159`) — shared contribution across the project tasks above.

## Data and findings

The application targets `ais113.preliminary` on the assigned database. The live table and its values were checked by the team during setup. User-reported checks found 349,563 rows; `loan_amount_000s` and `applicant_income_000s` are in thousands of dollars, `owner_occupancy = 1` means owner-occupied as a principal dwelling, and `action_taken = 3` means denied by the financial institution. The three denial-reason code/name pairs can contain NULLs, which must not be counted as reasons.

The user has reported these three end-to-end runs through the application:

1. Loan amount greater than income: `COUNT(*)` returned `260878`. The first run's model answer was only the number; after that run, the answer prompt was refined to request a concise explanatory sentence. A local model smoke test using the same user-provided result table returned “260,878 applications had a loan amount greater than the applicant's income”; that smoke test did not re-run the database.
2. Average applicant income for owner-occupied applications: `AVG(applicant_income_000s)` returned `159.5787796617714156` (thousands of dollars); the model explained this as approximately `$159,580`.
3. Most common denial reason among denied applications: the query returned “Debt-to-income ratio” with `11821` reports. This counts non-NULL reason entries across the three reason slots, not distinct applications.

These are user-pasted live outputs, not independently captured runs by the author. Earlier user-reported ILAB runner checks returned 349,563 rows for a count query, `(0 rows)` for an empty query, and rejected an `UPDATE`. `demo.mp4` is the core-project demo; the previous `extracreditdemo.mp4` showed NULL loan amounts for the highest-loan question, so it was removed and must be replaced with a corrected frontend recording.

Challenges included keeping NULL denial-reason slots out of the frequency count and getting the local Windows model runtime working: the CPU wheel failed on the test machine, so the tested setup uses the CUDA 12.4 wheel. An interesting data detail is that some applications lack an income or loan amount, so comparisons and averages must preserve SQL's NULL behavior.

**Extra credit:** Implemented a local React frontend with Bootstrap styling. It submits questions to the existing model/SSH/database workflow, shows a sortable results table and summary, supports repeated questions, and has a toggleable four-section debugging view. The user later reported that an example question worked in the browser after the updated ILAB runner was installed. The exact question and returned data were not provided, so this is user-reported verification rather than an independently captured result.

## Files

- `database_llm.py` — local model, prompt construction, SQL validation, SSH workflow, and interactive question loop.
- `web_app.py` — loopback-only HTTP service connecting the browser to the local model and ILAB query runner.
- `frontend/` — React UI, Bootstrap dependency, npm lockfile, and production build served by `web_app.py`.
- `ilab_script.py` — standalone ILAB runner; accepts one SELECT query as its first command-line argument and prints psql's aligned table. Its optional `--json` mode returns structured rows for the browser.
- `database_prompt.txt` — schema columns and SQL-generation rules.
- `load_preliminary.sql` — the Project 2 submission's copy of the Preliminary loader originally created for Project 1. It expects the source CSV; the large CSV is not included.
- `requirements.txt` and `requirements-windows-cuda.txt` — pinned Python dependencies and tested Windows CUDA setup.
- `ai_chat_logs/project-3-reconstructed-chat.txt` — one chronological Q&A-style reconstruction showing the project's incremental checks and a single final disclaimer.
- `frontend_demo_checklist.md` — exact steps to run and record the extra-credit UI without exposing credentials.
- The flattened `realtosubmit/` folder holds the upload-ready frontend sources, production build, and core-project demonstration. Record the replacement extra-credit demo before final upload.

The results-summary prompt is completely assembled in `build_results_prompt()` in `database_llm.py`, so a separate prompt file is not needed.
The prior extra-credit recording showed NULL loan amounts for a highest-loan question and was removed from the upload folder. Record a replacement as `realtosubmit/extracreditdemo.mp4` using [the recording guide](../revisions/recording-new-extra-credit-video.md).

**Database setup warning:** `load_preliminary.sql` drops any existing `Preliminary` and staging tables before rebuilding them. Run it only in a fresh, disposable database, with the source CSV in the psql client's working directory. Do not run it against the shared assigned database; that database is already provisioned.

## Model and packages

- **Model:** Qwen2.5-Coder-3B-Instruct-GGUF, `Q5_K_M` quantization, 3.09 billion parameters (under the 4-billion limit). The Q5_K_M file is about 2.44 GB; it is downloaded outside this submission folder.
- **Default model path:** `~/.cache/models/qwen2.5-coder-3b-instruct-q5_k_m.gguf`. On Windows this is under the current user's home directory. Set `QWEN_GGUF_PATH` if the file is elsewhere.
- **Tested Python:** 3.11.
- **Base packages:** `llama-cpp-python==0.3.36`, `sqlglot==30.37.0`, `paramiko==5.1.0`.
- **Tested Windows GPU packages:** CUDA 12.4 `nvidia-cuda-runtime-cu12==12.4.127` and `nvidia-cublas-cu12==12.4.5.8`, as pinned in `requirements-windows-cuda.txt`.

### Windows installation

From the repository root in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r .\tosubmit\requirements-windows-cuda.txt
```

Download the `qwen2.5-coder-3b-instruct-q5_k_m.gguf` file from the model repository linked under [Sources and licenses](#sources-and-licenses), and place it at the default path above. If you choose another location, set the path for the current PowerShell session:

```powershell
$env:QWEN_GGUF_PATH = "C:\path\to\qwen2.5-coder-3b-instruct-q5_k_m.gguf"
```

### Linux/macOS CPU installation

Install Python 3.11 and a C++ compiler with CMake (for example, the Xcode Command Line Tools on macOS or `build-essential` and `cmake` on Debian/Ubuntu). The base requirements build/run `llama-cpp-python` without the Windows CUDA packages:

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r tosubmit/requirements.txt
```

For Windows CPU-only setup, use the same base requirements instead of the CUDA-specific file. A compatible C++ build toolchain may be needed if pip builds `llama-cpp-python` locally:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r .\tosubmit\requirements.txt
```

The Windows CUDA setup above is the only local model runtime exercised by the team. The Linux/macOS and CPU instructions are provided for reproducibility but are not claimed as tested.

### Frontend packages

The React interface uses Bootstrap 5.3.3 and is bundled locally (no runtime CDN is needed). Install Node.js/npm, then from PowerShell in the repository root. `npm ci` restores the exact local React/Vite dependencies before building; do not submit the generated `node_modules/` directory.

```powershell
Set-Location .\tosubmit\frontend
npm ci
npm run build
Set-Location ..\..
```

## Secure database and SSH setup

The local application prompts for the ILAB hostname and username and obtains the SSH password using `getpass`; the password is not echoed or saved by the app. Do not put credentials in the source, command-line arguments, chat, or a recording.

Paramiko loads the user's system `known_hosts` entries and rejects unknown or changed host keys. Before first use, verify the fingerprint for `ilab.cs.rutgers.edu` through a trusted Rutgers channel, then connect once with OpenSSH so its verified key is saved in `known_hosts`:

```powershell
ssh <NetID>@ilab.cs.rutgers.edu
```

The remote runner invokes `psql` on ILAB. `psql` uses libpq settings such as `PGHOST`, `PGUSER`, and `PGDATABASE`; the runner defaults `PGHOST` to `postgres.cs.rutgers.edu`. If the assigned database requires a database password, use the course-approved secure method (for example, a properly permissioned `~/.pgpass` on ILAB), not a password in the app or command line. Never send credentials to the assistant.

On ILAB, set `PGDATABASE` to the database name assigned by the course, and `PGUSER` to your NetID. The schema name `ais113` is not necessarily the database name; the application queries the `ais113.preliminary` relation inside the selected database.

## Run instructions

### 1. Install the ILAB runner

From PowerShell in the repository root, copy the standalone runner to your ILAB home directory. Re-copy it after updating the local file; the Task 6 browser frontend requires its `--json` option:

```powershell
scp .\tosubmit\ilab_script.py <NetID>@ilab.cs.rutgers.edu:~/ilab_script.py
```

Replace `<NetID>` with your Rutgers NetID. On ILAB, verify that `psql` can connect using your course-provided database configuration, then verify the structured-results mode used by the web frontend:

```sh
python3 ~/ilab_script.py "SELECT COUNT(*) AS total FROM ais113.preliminary;"
python3 ~/ilab_script.py "SELECT 1 AS no_rows WHERE FALSE;"
python3 ~/ilab_script.py "SELECT 1 AS test" --json
```

The runner prints the headers and rows, including `(0 rows)` for an empty result, and rejects non-SELECT or multi-statement input. The final check should return JSON with a `test` column and a single value of `1`.

### 2. Run the local application

From PowerShell at the repository root, with the virtual environment activated:

```powershell
python .\tosubmit\database_llm.py
```

Enter `ilab.cs.rutgers.edu` (or press Enter to use the default), your Rutgers NetID, and your password at the hidden password prompt. Ask a question; the application displays generated SQL, the database result table, and the local model's explanation. Enter the exact lowercase string `exit` to stop. `--debug` also prints the raw local-model response; `--question "..."` runs one question and exits after it.

The app sends a safely shell-quoted query to `python3 "$HOME/ilab_script.py"` over Paramiko's encrypted SSH command channel. It does not open a local PostgreSQL port-forward; database access remains on ILAB, where the independent runner uses `psql`.

### 3. Run the browser frontend

First complete the host-key verification above and build the frontend. From PowerShell at the repository root:

```powershell
python .\tosubmit\web_app.py
```

The local model loads, then the terminal prompts for the ILAB host, username, and hidden password. These credentials stay in the terminal and are never sent to the browser. Once the server prints its URL, open `http://127.0.0.1:8000`. Submit another question from the same page without restarting; click column headings to sort, and use **Debug details** to inspect the question, generated SQL, database result, and model answer. The UI server binds only to `127.0.0.1`; stop it with Ctrl+C in the terminal.

The browser UI requires a successful ILAB account connection to return live data. It does not use mock or cached results in normal operation.

## Tests and verification status

From the repository root:

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
& .\.venv\Scripts\python.exe -m pip check
Set-Location .\tosubmit\frontend
npm ci
npm run build
npm audit
```

The local suite has 45 tests covering prompt construction, SQL parsing/rejection, runner behavior, SSH host-key and authentication handling, shell quoting, error recovery, structured results, the web API, and exact `exit` handling. These local SSH/model/database integration tests use mocks; they do not prove external connectivity. All 45 tests passed in this verification. The earlier dependency check reported no broken dependencies; the frontend production build passed and `npm audit` reported zero vulnerabilities after upgrading Vite to 6.4.6. Browser interaction was exercised against a local mock API, not ILAB; browser-to-ILAB operation still needs to be verified with the user's account.

The team/user has reported three successful CLI natural-language → local model → SSH → database → answer runs, detailed above. The user considers the existing core demo sufficient. The user also reports that an example question worked through the browser after updating the ILAB runner; no exact browser query/result was supplied. The replacement frontend demo must be recorded with a non-NULL highest-loan query; the checklist and recording guide explain how to capture it without exposing credentials.

## AI chat logs

The single included log is reconstructed to resemble an ordinary question-and-answer chat with a non-agentic assistant and to show progress from database discovery through submission checks. It is not a verbatim record; its only reconstruction disclaimer appears at the very end. The conversation includes the user's pasted successful query output. No credentials are included.

## Sources and licenses

- **Dataset:** The 2017 New Jersey HMDA data with plain-language labels and codes came from the [CFPB HMDA historic-data page](https://www.consumerfinance.gov/data-research/hmda/historic-data/). The [Data.gov HMDA catalog record](https://catalog.data.gov/dataset/hmda-public-data-starting-in-2017) describes the public dataset but provides no dataset license information. Attribute the CFPB as the source; do not imply a specific license that the dataset record does not state. The original, large CSV is not redistributed here.
- **SQL setup:** `load_preliminary.sql` is the copy included with this team's Project 2 submission (`../336-Project-2/tosubmit/load_preliminary.sql`); its original header identifies the Project 1 loader it reuses. The CSV source is attributed above. The full Project 2 normalized schema is not needed by this application, which queries `ais113.preliminary`.
- **Model:** [Qwen2.5-Coder-3B-Instruct-GGUF model card and weights](https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct-GGUF), licensed under the model repository's [Qwen Research License](https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct-GGUF/blob/main/LICENSE). Review that license before redistribution; model weights are not included.
- **Dependencies:** `llama-cpp-python` (MIT; [upstream](https://github.com/abetlen/llama-cpp-python)), SQLGlot (MIT; [upstream](https://github.com/tobymao/sqlglot)), Paramiko (LGPL-2.1; [upstream license](https://github.com/paramiko/paramiko/blob/main/LICENSE)), and NVIDIA CUDA runtime/cuBLAS packages (NVIDIA Proprietary Software; package terms apply). No dependency source code is copied into this submission.
- **Frontend dependencies:** React and React DOM (MIT; [React license](https://github.com/facebook/react/blob/main/LICENSE)), Bootstrap (MIT; [Bootstrap license](https://github.com/twbs/bootstrap/blob/main/LICENSE)), and Vite (MIT; [Vite license](https://github.com/vitejs/vite/blob/main/LICENSE)). They are installed from npm and bundled locally; no dependency source code is copied into this submission.
- No other group's code or data was knowingly incorporated. No model weights, database credentials, local caches, or database exports belong in `tosubmit/`.
