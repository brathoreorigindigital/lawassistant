import { useState } from "react";

export function QueryForm({ onSubmitQuestion, isLoading }) {
  const [question, setQuestion] = useState("");

  const handleSubmit = async (event) => {
    event.preventDefault();

    const trimmed = question.trim();
    if (!trimmed) {
      return;
    }
    await onSubmitQuestion(trimmed);
  };

  return (
    <form className="query-form" onSubmit={handleSubmit}>
      <label htmlFor="law-question">Your question</label>
      <textarea
        id="law-question"
        rows={5}
        placeholder="Ask anything — e.g. 'What is TDS on salary?', 'IPC Section 302 punishment', 'GST on real estate', 'RBI loan regulations'."
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
        disabled={isLoading}
      />
      <button type="submit" disabled={isLoading || !question.trim()}>
        {isLoading ? "Processing..." : "Ask Assistant"}
      </button>
    </form>
  );
}
