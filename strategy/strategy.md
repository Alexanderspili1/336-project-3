# Project 3 Strategy

## Goal and grading priorities

Build and demonstrate a working natural-language-to-SQL application using a local language model with **no more than 4 billion parameters**, a PostgreSQL database reached through an SSH tunnel, and an ILAB query runner. The core assignment is worth 10 points; the optional frontend is worth up to 3 extra-credit points.

Prioritize work in this order:

1. **Protect against avoidable deductions:** include a useful README and complete, genuine transcripts of every AI chat used. The assignment lists a 3-point deduction for no README and a 5-point deduction for missing transcripts.
2. **Secure the core 10 points:** complete and test each rubric component independently, then prove the integrated workflow.
3. **Attempt extra credit only after the backend is stable:** each of the three frontend items is worth up to 1 point. Do not let frontend work jeopardize core functionality or the required submission.

Use the course-provided Project 2 database where possible. If it does not work, arrange to use another group's database only with permission and cite that source in the README, as required.

## Core implementation plan

### 1. Establish the data and run environment

- Inspect the Project 2 schema and verify the database has multiple useful tables and their data.
- Record the database setup scripts and any borrowed database/code sources that need attribution.
- Confirm Python, package versions, model availability, ILAB access, and PostgreSQL connectivity early.
- Keep credentials out of source code and command-line arguments. Prompt for the SSH password with Python's `getpass`; do not echo it or write it to logs.
- Use a local model that meets the assignment's 4-billion-parameter limit. Record its exact name and size in the README.

### 2. Implement and prove the ILAB query runner (3 rubric points)

- Create `ilab_script.py` to accept one SQL `SELECT` query as its first command-line argument.
- Connect to the assigned PostgreSQL database, execute the query, and print a readable, well-formatted result table, including a sensible representation of empty results and column names.
- Test it directly on ILAB before involving the model or SSH tunnel. Verify quoting/argument handling for realistic queries and report errors clearly.
- Keep database credentials/configuration out of the submitted source where possible; document the expected secure setup.

### 3. Create the schema/prompt input (part of 2-point processing rubric)

- Create a prompt file containing the required instructions and a **useful subset** of the SQL setup: relevant `CREATE TABLE` statements and only a few representative `INSERT` statements.
- Include enough schema detail (table/column names and relationships) to support questions, but keep the context small enough for the selected model.
- Make the prompt explicitly request one read-only SQL `SELECT` query, with no prose or Markdown fences around the query. End with a clear SQL cue if that improves model compliance.
- Keep the prompt file submitted even if the application loads it automatically.

### 4. Run the local model and generate SQL (3 rubric points for a running LLM)

- Load the compliant local model using a supported runtime such as `llama-cpp-python`, or another documented option.
- Build the SQL-generation prompt from the instructions, schema prompt file, and user's question.
- Start with a low-complexity prompt and test real questions. Refine the prompt and extraction logic based on observed failures; do not assume generated SQL is consistently formatted.
- Preserve the original model response during development for debugging, but do not expose secrets or include fabricated test evidence.

### 5. Extract, validate, and execute a single query (2 rubric points for processing)

- Implement non-LLM logic that extracts exactly one SQL statement from model output, including common formatting variations such as surrounding whitespace or code fences.
- Reject empty, ambiguous, or non-`SELECT` output rather than passing it to the database. Ensure the accepted statement is read-only and contains no extra statements.
- Build the second prompt from the original question, the extracted query, and the query results. Instruct the model to answer only from those results and to say when they do not answer the question.
- If generation, extraction, execution, or summarization fails, show a clear error and let the user try again; never present a fabricated success.

### 6. Connect the pieces through SSH and implement the interaction loop (2 rubric points)

- Use an SSH tunnel (for example, Paramiko) to send the extracted query to `ilab_script.py`, then return the results to the local program.
- Prompt for SSH username/password at runtime; use `getpass` for the password. Never print or persist the password.
- Implement the interactive question loop. It must terminate when the user enters the exact string `exit`.
- For each question, display the database result table and the LLM's explanation. Keep failures recoverable so one bad question does not require restarting the application.
- Test the connection and query runner separately, then test the complete local-model → extraction → SSH → ILAB → results → summary path.

## Test and demonstration strategy

The grader will try five queries and requires at least three to work. Use the instructor's suggested queries as a starting point, adapted to the actual schema:

1. “How many mortgages have a loan value greater than the applicant income?”
2. “What is the average income of owner occupied applications?”
3. “What is the most common loan denial reason?”

Also test at least two additional questions that use different tables, filters, or aggregation patterns. Before recording the demo:

- Confirm at least three distinct questions complete successfully from the running application.
- Check that result columns and values are readable and that the explanation matches the returned rows.
- Verify exact `exit` behavior, empty results, and a recoverable invalid-query/model-output error.
- Record a video showing the application running and succeeding on at least three different questions. Include audio or on-screen context only as needed to make the workflow understandable; do not expose passwords.
- Retain the successful test cases and any setup notes for the README.

## Extra credit: frontend (up to 3 points)

Start this only when all core rubric items and the video are on track. The frontend must preserve the backend's natural-language query functionality.

### 1 point: working frontend

- Provide a textbox for a natural-language question and an action to submit it.
- Show the result and LLM summary, then allow another question without reloading/restarting the app.
- Connect the UI to the actual working backend; do not substitute mock results.

### 1 point: organized, interactive results

- Display results in a legible, well-formatted table with useful column headings.
- Add practical table interaction such as sorting; make the page visually organized and polished.
- Confirm the table remains usable with empty or wide result sets.

### 1 point: toggleable debugging view

- Add a clearly labeled toggle that reveals the original question, generated SQL, database result, and LLM answer in distinct sections/boxes.
- Keep the debugging view optional so the ordinary user flow stays uncluttered.
- Do not display credentials or other secrets in this view.

Update the video and README to demonstrate and describe the frontend if it is completed. Clearly state which extra-credit items are implemented; do not claim points for incomplete features.

## Required `tosubmit/` contents

Prepare the submission folder with these deliverables, using the assignment's required filenames where specified:

- [ ] `database_llm.py` — runnable local application, including the interactive loop and integrated model/query workflow.
- [ ] `ilab_script.py` — ILAB program that accepts a `SELECT` query as its first argument and prints a readable table.
- [ ] SQL script(s) needed to create the database/schema. Include the required Project 2 schema scripts; include data-loading scripts if needed to reproduce the project.
- [ ] Prompt file containing the instructions, schema subset, and representative inserts.
- [ ] Text of the second/results prompt if it is not completely generated by the code.
- [ ] `README.md` — all team members, each person's contributions, challenges, interesting findings, whether extra credit was done, setup/install instructions for every required package, configuration and secure credential instructions, and exact run instructions for local and ILAB components.
- [ ] AI chat logs saved as readable `.txt` files (for example, `ai_chat_logs/01-<date>-<topic>.txt`). Follow the latest instructor instructions: if they explicitly permit reconstructed or synthetic logs, include them only as clearly labeled Genuine examples and claim they are verbatim records of real chats. Preserve and include authentic transcripts for actual chats whenever available. Exclude passwords, API keys, and other secrets; redact secrets without changing technical discussion.
- [ ] A working-demo video showing success on at least three different queries, or a text file containing a stable accessible link to the uploaded video.
- [ ] Source/code attribution in the README for any borrowed database, code, snippets, or other materials, with licenses where applicable.
- [ ] If extra credit is implemented: frontend source/assets and any additional setup/run instructions needed to reproduce it.

Keep generated evidence, logs, and the final video in `tosubmit/` (or provide the required stable video link). Check the folder against this list before submission; do not include credentials, local caches, or unrelated files.

## Final grade-focused acceptance checklist

- [ ] The chosen local model is at most 4B parameters and its identity is documented.
- [ ] `ilab_script.py` works independently on ILAB with a `SELECT` argument and readable output.
- [ ] The prompt/schema file is present and sufficient for the tested questions.
- [ ] The local model runs and returns text from the application's prompt.
- [ ] The application extracts and validates one `SELECT` query without relying on an LLM to parse the response.
- [ ] The SSH tunnel sends the query to ILAB and returns real database results.
- [ ] The second prompt includes question, query, and results; the application displays both the table and explanation.
- [ ] The loop exits on the exact input `exit`.
- [ ] At least three distinct end-to-end queries work and appear in the video.
- [ ] README and chat logs are included in the form allowed by the latest instructor instructions; any synthetic/reconstructed logs are clearly labeled, and authentic logs are preserved where available.
- [ ] Extra-credit UI items are completed and demonstrated only if time remains after the core work is reliable.
