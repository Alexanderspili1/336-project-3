# HMDA Natural-Language Assistant

This folder is flattened for Canvas upload. Restore files named `frontend__...` under `frontend/` before building or running the frontend; each `__` represents a directory separator. The editable source and built frontend assets are both included.

## Team

We are Alexander Spiliotopoulos (`ais113`), Jake Giacone (`jpg258`), Ashar Zaide (`aaz41`), and Mahdi Bandali (`mfb159`). We shared the database/schema work, implementation, testing, and documentation.

## Project notes

- **Challenge:** We found it challenging to handle missing values correctly and set up the local model runtime on Windows.
- **Interesting finding:** We found that denial reasons occupy three nullable fields, so the most common reason counts non-null reason reports, not distinct applications.
- **Extra credit:** We completed the frontend, which supports repeat questions, a sortable results table, summaries, and an optional debugging view.
- **Model:** We used Qwen2.5-Coder-3B-Instruct-GGUF, Q5_K_M, 3.09 billion parameters (about 2.44 GB). Download the [model](https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct-GGUF) and place it at `~/.cache/models/qwen2.5-coder-3b-instruct-q5_k_m.gguf`, or set `QWEN_GGUF_PATH`.

## Install and run

Requires Python 3.11, Node.js/npm for the frontend, and a local Qwen GGUF model. On Windows with a supported NVIDIA CUDA 12.4 runtime, from this folder:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\requirements-windows-cuda.txt
```

For Windows CPU-only, use the base requirements instead of the CUDA-specific file:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r .\requirements.txt
```

For Linux or macOS CPU-only setup, install Python 3.11 and a C++ compiler with CMake so pip can build `llama-cpp-python` if no compatible wheel is available:

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Only the Windows CUDA setup was exercised by the team; CPU and macOS/Linux instructions are provided but are not claimed as tested. Download the Qwen2.5-Coder-3B-Instruct Q5_K_M GGUF model separately. Use the default cache path described in the README or set `QWEN_GGUF_PATH`.

Verify the ILAB host key through a trusted Rutgers source, then copy the query runner:

```powershell
scp .\ilab_script.py <NetID>@ilab.cs.rutgers.edu:~/ilab_script.py
```

On ILAB, set `PGHOST=postgres.cs.rutgers.edu`, `PGUSER` to your NetID, and `PGDATABASE` to the database name assigned by the course. The schema name `ais113` is not necessarily the database name; the application queries `ais113.preliminary` inside the selected database. Configure any database password through an approved protected method (for example, `~/.pgpass`), not in source or command arguments:

```sh
python3 ~/ilab_script.py 'SELECT 1 AS test'
```

Run the local command-line app; it prompts for the ILAB username and hidden SSH password:

```powershell
python .\database_llm.py
```

For the frontend, restore the flattened frontend files to their original paths, then run `npm ci` and `npm run build` in `frontend/`. From this folder, start it with:

```powershell
python .\web_app.py
```

Do not put credentials in source files or command-line arguments. The query schema prompt is `database_prompt.txt`; the answer prompt is generated in `database_llm.py`.

## Included records and attribution

The folder includes the core-project recording `demo.mp4`, the frontend extra-credit recording `extracreditdemo.mp4`, and the chat log `ai_chat_logs_project-3.txt`.

`load_preliminary.sql` is the copy included with our Project 2 submission; its original header identifies the Project 1 loader it reuses. The 2017 New Jersey HMDA dataset is from the [CFPB](https://www.consumerfinance.gov/data-research/hmda/historic-data/); its data page does not specify a license. The model is distributed under the [Qwen Research License](https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct-GGUF/blob/main/LICENSE). Python and frontend dependencies are listed in the requirements files and npm package manifest; we did not copy dependency source code into this submission.

