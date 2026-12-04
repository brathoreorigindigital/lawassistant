export function QuestionHistory({ history, onClear }) {
  if (!history?.length) return null;

  return (
    <section className="history-wrap" aria-label="Question history">
      <div className="history-header">
        <h2>Question History</h2>
        <button className="clear-btn" onClick={onClear} type="button">
          Clear
        </button>
      </div>
      <ol className="history-list">
        {history.map((item, idx) => (
          <li key={idx} className="history-item">
            <p className="history-question">{item.question}</p>
            <p className="history-answer">{item.answer}</p>
            {item.sources?.length > 0 && (
              <p className="history-sources">
                Sources: {item.sources.join(", ")}
              </p>
            )}
            <time className="history-time">
              {item.timestamp.toLocaleTimeString()}
            </time>
          </li>
        ))}
      </ol>
    </section>
  );
}
