const DOMAIN_LABELS = {
  legal: "Legal",
  taxation: "Taxation",
  banking: "Banking",
  education: "Education",
};

export function AnswerPanel({ answer, sources, error, isLoading, domainsUsed }) {
  if (isLoading) {
    return <p className="status loading">Routing query to relevant knowledge base and generating response...</p>;
  }

  if (error) {
    return <p className="status error">{error}</p>;
  }

  if (!answer) {
    return <p className="status idle">Answer will appear here once you submit a question.</p>;
  }

  return (
    <section className="answer-wrap" aria-live="polite">
      <article>
        <h2>Generated Answer</h2>
        {domainsUsed?.length > 0 && (
          <div className="domain-badges">
            {domainsUsed.map((d) => (
              <span key={d} className={`domain-badge domain-badge--${d}`}>
                {DOMAIN_LABELS[d] ?? d}
              </span>
            ))}
          </div>
        )}
        <p className="answer-text">{answer}</p>
      </article>

      {sources?.length > 0 ? (
        <article>
          <h3>Sources</h3>
          <ul className="source-list">
            {sources.map((source, idx) => (
              <li key={`${source}-${idx}`}>{source}</li>
            ))}
          </ul>
        </article>
      ) : null}
    </section>
  );
}