import React, { useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import "bootstrap/dist/css/bootstrap.min.css";
import "./styles.css";

const examples = [
  {
    question: "How many applications had a loan amount greater than the applicant's income?",
    label: "Loan vs. income",
  },
  {
    question: "What was the average applicant income for owner-occupied applications?",
    label: "Owner-occupied income",
  },
  {
    question: "What was the most common denial reason?",
    label: "Denial reasons",
  },
  {
    question: "Show the 25 applications with the highest non-NULL loan amounts.",
    label: "Highest loan amounts",
  },
];

function compareValues(left, right) {
  if (left === null || left === undefined) return right == null ? 0 : 1;
  if (right === null || right === undefined) return -1;
  const leftNumber = Number(left);
  const rightNumber = Number(right);
  if (left !== "" && right !== "" && Number.isFinite(leftNumber) && Number.isFinite(rightNumber)) {
    return leftNumber - rightNumber;
  }
  return String(left).localeCompare(String(right), undefined, {
    numeric: true,
    sensitivity: "base",
  });
}

function ResultsTable({ columns, rows, sort, onSort }) {
  const sortedRows = useMemo(() => {
    if (sort.column === null) return rows;
    return rows
      .map((row, originalIndex) => ({ row, originalIndex }))
      .sort((left, right) => {
        const order = compareValues(
          left.row[sort.column],
          right.row[sort.column],
        );
        return (sort.direction === "ascending" ? order : -order)
          || left.originalIndex - right.originalIndex;
      })
      .map(({ row }) => row);
  }, [rows, sort]);

  if (!columns.length) {
    return <p className="empty-state">The query returned no columns.</p>;
  }

  return (
    <div className="table-scroll table-responsive" role="region" aria-label="Database results" tabIndex="0">
      <table className="table table-hover table-sm mb-0 align-middle">
        <thead>
          <tr>
            {columns.map((column, index) => {
              const active = sort.column === index;
              const ariaSort = active ? sort.direction : "none";
              return (
                <th key={`${column}-${index}`} aria-sort={ariaSort}>
                  <button
                    className="sort-button"
                    type="button"
                    onClick={() => onSort(index)}
                    title={`Sort by ${column}`}
                  >
                    {column}
                    <span className="sort-indicator" aria-hidden="true">
                      {active ? (sort.direction === "ascending" ? "↑" : "↓") : "↕"}
                    </span>
                  </button>
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {sortedRows.map((row, rowIndex) => (
            <tr key={rowIndex}>
              {columns.map((column, index) => (
                <td key={`${column}-${index}`} title={row[index] ?? "NULL"}>
                  {row[index] === null ? <span className="null-value">NULL</span> : row[index]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length === 0 && (
        <p className="empty-state">No rows matched this question. The query completed successfully.</p>
      )}
    </div>
  );
}

function App() {
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [debugOpen, setDebugOpen] = useState(false);
  const [sort, setSort] = useState({ column: null, direction: "ascending" });

  async function submitQuestion(event) {
    event.preventDefault();
    setError("");
    setResult(null);
    setSort({ column: null, direction: "ascending" });
    setLoading(true);
    try {
      const response = await fetch("/api/query", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.error || `The request failed (${response.status}).`);
      }
      setResult(payload);
    } catch (requestError) {
      setError(requestError.message || "The request failed. Check the local server and try again.");
    } finally {
      setLoading(false);
    }
  }

  function sortBy(column) {
    setSort((current) => ({
      column,
      direction:
        current.column === column && current.direction === "ascending"
          ? "descending"
          : "ascending",
    }));
  }

  return (
    <main className="app-shell container">
      <header className="topbar d-flex align-items-center justify-content-between">
        <a className="brand" href="/" aria-label="HMDA Data Assistant home">
          <span className="brand-mark" aria-hidden="true">H</span>
          <span>HMDA <span className="brand-light">Data Assistant</span></span>
        </a>
        <span className="connection-status"><span /> Local model · ILAB database</span>
      </header>

      <section className="hero">
        <p className="eyebrow">NATURAL LANGUAGE · READ-ONLY SQL</p>
        <h1>Ask a question.<br /><span>Explore the data.</span></h1>
        <p className="hero-copy">
          Ask about the HMDA application data in plain English. Your question is
          translated locally, checked, and answered from live query results.
        </p>
      </section>

      <section className="question-card card shadow-sm" aria-labelledby="question-title">
        <div className="section-heading">
          <div>
            <p className="eyebrow">YOUR QUESTION</p>
            <h2 id="question-title">What would you like to know?</h2>
          </div>
          <span className="read-only-badge">READ-ONLY</span>
        </div>
        <form onSubmit={submitQuestion}>
          <label className="sr-only" htmlFor="question">Ask a database question</label>
          <textarea
            className="question-input form-control"
            id="question"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="e.g. What was the average applicant income for owner-occupied applications?"
            maxLength={2000}
            rows={3}
            required
          />
          <div className="form-footer">
            <span className="privacy-note">Questions and results stay in this local session.</span>
            <button className="submit-button btn btn-primary" type="submit" disabled={loading || !question.trim()}>
              {loading ? <><span className="spinner" /> Working…</> : <>Ask question <span aria-hidden="true">→</span></>}
            </button>
          </div>
        </form>
        <div className="examples">
          <span>Try an example</span>
          {examples.map(({ question: example, label }) => (
            <button key={example} type="button" onClick={() => setQuestion(example)}>
              {label}
            </button>
          ))}
        </div>
      </section>

      {error && (
        <section className="error-card alert alert-danger" role="alert">
          <span className="error-icon" aria-hidden="true">!</span>
          <div>
            <strong>Couldn’t complete that question</strong>
            <p>{error}</p>
            <span>Check the question or local server, then try again.</span>
          </div>
        </section>
      )}

      {result && (
        <section className="results" aria-live="polite">
          <div className="results-heading">
            <div>
              <p className="eyebrow">QUERY COMPLETE</p>
              <h2>Here’s what the data says</h2>
            </div>
            <button
              className="debug-toggle"
              type="button"
              aria-expanded={debugOpen}
              aria-controls="debug-panel"
              onClick={() => setDebugOpen((open) => !open)}
            >
              <span aria-hidden="true">⌘</span> {debugOpen ? "Hide details" : "Debug details"}
            </button>
          </div>

          <article className="answer-card card shadow-sm">
            <div className="answer-icon" aria-hidden="true">✦</div>
            <div>
              <p className="eyebrow">AI SUMMARY</p>
              <p className="answer-text">{result.answer}</p>
            </div>
          </article>

          <article className="data-card card shadow-sm">
            <div className="data-card-heading">
              <div>
                <p className="eyebrow">DATABASE RESULTS</p>
                <h3>Query output</h3>
              </div>
              <span className="row-count">
                {result.rows.length.toLocaleString()} {result.rows.length === 1 ? "row" : "rows"}
              </span>
            </div>
            <ResultsTable
              columns={result.columns}
              rows={result.rows}
              sort={sort}
              onSort={sortBy}
            />
            {result.columns.length > 0 && (
              <p className="table-hint">Select a column heading to sort. Scroll horizontally to view wide results.</p>
            )}
          </article>

          <div id="debug-panel" className={`debug-panel${debugOpen ? " is-open" : ""}`} hidden={!debugOpen}>
            <div className="debug-heading">
              <div>
                <p className="eyebrow">TRANSPARENT BY DESIGN</p>
                <h3>Debug details</h3>
              </div>
              <span>Query pipeline</span>
            </div>
            <div className="debug-grid">
              <section className="debug-box">
                <h4><span>01</span> Original question</h4>
                <pre>{result.question}</pre>
              </section>
              <section className="debug-box">
                <h4><span>02</span> Generated SQL</h4>
                <pre>{result.sql}</pre>
              </section>
              <section className="debug-box debug-wide">
                <h4><span>03</span> Database result</h4>
                <pre>{result.result_text}</pre>
              </section>
              <section className="debug-box debug-wide">
                <h4><span>04</span> LLM answer</h4>
                <pre>{result.answer}</pre>
              </section>
            </div>
          </div>
        </section>
      )}

      <footer>
        <span>HMDA Data Assistant</span>
        <span>Local inference · Read-only queries · No credentials in browser</span>
      </footer>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
