import { useOutletContext } from "react-router-dom";

export function HistoryPage() {
  const { history } = useOutletContext();

  if (!history.length) {
    return (
      <section className="card">
        <header className="card-header">
          <p className="eyebrow">History</p>
          <h1>Question History</h1>
          <p className="subtitle">
            Questions you ask on the Legal Research page will appear here during your session.
          </p>
        </header>
        <p className="status idle">No questions asked yet.</p>
      </section>
    );
  }

  return (
    <section className="card">
      <header className="card-header">
        <p className="eyebrow">History</p>
        <h1>Question History</h1>
      </header>
      <ol className="history-list">
        {history.map((item, idx) => (
          <li key={idx} className="history-item">
            <p className="history-question">{item.question}</p>
            <p className="history-answer">{item.answer}</p>
            {item.sources?.length > 0 && (
              <p className="history-sources">Sources: {item.sources.join(", ")}</p>
            )}
            <time className="history-time">{new Date(item.timestamp).toLocaleString()}</time>
          </li>
        ))}
      </ol>
    </section>
  );
}
