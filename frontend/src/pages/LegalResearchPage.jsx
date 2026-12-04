import { useOutletContext } from "react-router-dom";
import { QueryForm } from "../components/QueryForm";
import { AnswerPanel } from "../components/AnswerPanel";
import { QuestionHistory } from "../components/QuestionHistory";
import "../styles/legal-page.css";

export function LegalResearchPage() {
  const {
    answer,
    sources,
    domainsUsed,
    error,
    isLoading,
    history,
    submitQuestion,
    clearHistory,
  } = useOutletContext();

  return (
    <>
      <section className="card">
        <header className="card-header">
          <p className="eyebrow">OmniCounsel</p>
          <h1>Multi-Domain Assistant</h1>
          <p className="subtitle">
            Ask questions about law, taxation, banking, or education. The assistant automatically routes your query to the right knowledge base.
          </p>
        </header>

        <QueryForm onSubmitQuestion={submitQuestion} isLoading={isLoading} />

        <AnswerPanel
          answer={answer}
          sources={sources}
          domainsUsed={domainsUsed}
          error={error}
          isLoading={isLoading}
        />
      </section>

      <QuestionHistory history={history} onClear={clearHistory} />
    </>
  );
}