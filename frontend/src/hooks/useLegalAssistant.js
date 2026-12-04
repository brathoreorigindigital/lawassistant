import { useState } from "react";
import { askAgent } from "../services/legalAssistantApi";

export function useLegalAssistant() {
  const [isLoading, setIsLoading] = useState(false);
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState([]);
  const [domainsUsed, setDomainsUsed] = useState([]);
  const [error, setError] = useState("");
  const [history, setHistory] = useState([]);

  const submitQuestion = async (question) => {
    setIsLoading(true);
    setError("");
    setDomainsUsed([]);

    try {
      const data = await askAgent(question);
      const resolvedAnswer = data?.answer || "No answer returned.";
      const resolvedSources = Array.isArray(data?.sources) ? data.sources : [];
      const resolvedDomains = Array.isArray(data?.domains_used) ? data.domains_used : [];

      setAnswer(resolvedAnswer);
      setSources(resolvedSources);
      setDomainsUsed(resolvedDomains);

      setHistory((prev) => [
        {
          question,
          answer: resolvedAnswer,
          sources: resolvedSources,
          timestamp: new Date(),
        },
        ...prev,
      ]);
    } catch (err) {
      setAnswer("");
      setSources([]);
      setError(err?.message || "Unable to fetch answer from backend.");
    } finally {
      setIsLoading(false);
    }
  };

  const clearHistory = () => setHistory([]);

  return {
    answer,
    sources,
    domainsUsed,
    error,
    isLoading,
    history,
    submitQuestion,
    clearHistory,
  };
}
