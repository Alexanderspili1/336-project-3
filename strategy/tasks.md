# Agent task prompts

Run these prompts in order. Keep the required 10-point backend and submission requirements ahead of optional frontend work. Each agent should inspect the repository before changing files, preserve unrelated work, and report what it changed and how it verified the result.

Since agents are being used, reconstruct chat log style converstaions in place of logs, and plcae in the tosubmit folder, create atleast 1 for each task, make them as authentic as possible.

## Task 1 — Inspect the database and establish the project setup

> Inspect the Project 2 database scripts and schema in this repository. Identify the tables, relationships, and data needed for the instructor's suggested questions: mortgages whose loan value exceeds applicant income, average income for owner-occupied applications, and the most common loan denial reason. Verify whether the supplied database has sufficient tables and data. Reuse its scripts where possible; do not copy code or data from elsewhere without recording the source and applicable license for the README.
>
> Set up the Python project and choose a locally runnable model of no more than 4 billion parameters. Record the model's exact name/size and required packages. Do not put credentials in source files or command-line arguments. If database access, model downloads, or other steps require the user's account or machine, give the user specific, step-by-step instructions and continue with all work that can be done without those steps.
>
> Report the schema subset needed for the prompt and any blockers before proceeding. Do not fabricate database results or claim that external connectivity was verified when it was not.

## Task 2 — Build and verify the ILAB query runner

> Implement `ilab_script.py` for ILAB. It must take one SQL `SELECT` query as its first command-line argument, run it against the assigned PostgreSQL database, and print column headings and rows in a readable table, including an understandable empty-result display. Handle argument/connection/query errors clearly and close resources reliably. Keep credentials out of the submitted source and avoid exposing passwords in errors or logs.
>
> Test the runner independently where access is available. If ILAB credentials or access are not available to you, do not claim a successful remote test: give the user exact, step-by-step instructions to configure access securely and test the script, and include a local test or other verification that is possible.

## Task 3 — Implement local model prompting and safe SQL handling

> Create the required prompt file using the relevant `CREATE TABLE` statements and only a few representative `INSERT` statements from the project schema. Include explicit instructions to return one read-only SQL `SELECT` statement with no surrounding explanation or Markdown, and keep the prompt small enough for the chosen model. Keep the prompt file in the submission deliverables.
>
> Implement the local model workflow in `database_llm.py`: combine the prompt instructions, schema prompt, and user's question; run the selected model locally; and preserve its raw response for debugging without recording secrets. Add deterministic non-LLM parsing that extracts exactly one `SELECT` statement and rejects empty, ambiguous, multi-statement, or non-SELECT output before execution. Handle common response formatting, such as whitespace and code fences. Build the second prompt from the original question, extracted SQL, and actual query results, instructing the model to answer only from those results and to say when they are insufficient.
>
> Test prompt generation, extraction/rejection, and result-based answer generation with focused cases. Never invent query results or present an error as a successful answer.

## Task 4 — Integrate the SSH workflow and interactive application

> Complete `database_llm.py` by connecting the local model and validated query to `ilab_script.py` through an SSH tunnel (Paramiko or another suitable documented approach). Prompt for SSH credentials at runtime and use Python `getpass` for the password; never echo, persist, log, or display credentials. Return and display both the readable database result table and the model's explanation.
>
> Implement the interactive question loop so it exits only when the user enters the exact string `exit`. Make model, extraction, SSH, database, and summarization errors clear and recoverable so the user can try another question. Keep the ILAB runner independently usable.
>
> Test each boundary and the complete local-model → SQL validation → SSH/ILAB → database results → explanation path where access permits. If an external account, host, or credential must be supplied by the user, give exact, step-by-step setup and verification instructions rather than asking them to expose secrets in chat or claiming the integration passed without evidence.

## Task 5 — Verify, document, and prepare the submission

> Run the available tests and fix issues that prevent the core assignment from working. Verify at least three distinct end-to-end questions, including the instructor's suggested questions where the actual schema supports them. Also check exact `exit` behavior, empty results, readable output, and a recoverable invalid/model-output error. Do not claim a query succeeded unless it was actually run against the database.
>
> Prepare `tosubmit/` with the required deliverables: `database_llm.py`, `ilab_script.py`, required database setup SQL, the schema/instructions prompt file, the second prompt text if it is not fully generated by code, `README.md`, AI chat logs, and a working-demo video or stable video link. The README must identify team members and contributions, challenges, interesting findings, extra-credit status, all package installation steps, secure configuration, exact local and ILAB run instructions, model identity/size, and citations/licenses for borrowed materials.
>
> Include authentic transcripts for real chats when available. The assignment permits fabricated logs for agentic programming; if any synthetic logs are used, label them plainly as synthetic/fabricated and never claim they are verbatim records of real conversations. Redact secrets without changing technical discussion. Check that the submission contains no credentials, local caches, or unrelated files.
>
> If names, individual contributions, or other facts only the team can supply are missing, do not guess: ask the user for the missing information or leave clearly marked fields and give the user specific, step-by-step instructions to complete them. For the demo video, first create a reproducible script/checklist; if recording or uploading requires the user's computer or account, give exact steps and ensure the requested video/link file location and format are clear.

## Optional Task 6 — Add frontend extra credit only after the core is stable

> Only begin after Tasks 1–5 are working and the core demo/submission are on track. Add a frontend connected to the real backend, with a natural-language question input, result table, LLM summary, and ability to submit another question without restarting. Make the table legible and interactive (for example, sortable), including empty and wide results. Add an optional debugging view with separate sections for the original question, generated SQL, database result, and LLM answer; never display credentials.
>
> Update the README and demo to describe and show only extra-credit features that are actually complete. If a browser, deployment, account, or recording step requires user action, provide specific, step-by-step instructions. Do not let frontend work compromise the core assignment.
