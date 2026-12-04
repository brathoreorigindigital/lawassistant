---
name: frontend-implement
description: >
  Guidelines for implementing frontend features in this React law-assistant project.
  Use this skill whenever adding or modifying a React component, custom hook, service-layer call,
  CSS style, or any UI state/workflow logic. Trigger even when the user says things like
  "add a UI panel", "show the strategy plan", "wire up the API call", "add a loading state",
  or "style the results" — not just explicit frontend mentions.
---

# Frontend Implementation Guidelines

This project's frontend is a React SPA with a clean three-layer architecture: pages → custom hooks →
service layer → HTTP client. Keep new work within this structure.

## Architecture at a glance

```
Page component (LegalResearchPage.jsx)
  └── useLegalAssistant hook   (all state + side-effects)
        └── legalAssistantApi  (endpoint wrappers)
              └── httpClient   (timeout-aware fetch wrapper)
```

## 1. Component conventions

- **Pages** live in `src/pages/` — one file per page, responsible only for layout and prop plumbing.
- **Shared UI pieces** live in `src/components/` — keep them stateless where possible.
- **No business logic in JSX** — fetch calls, state transitions, and derived values belong in the hook.
- Use functional components with hooks; no class components.

```jsx
// Good — thin page, logic in hook
export default function LegalResearchPage() {
  const { answer, sources, isLoading, submitQuery } = useLegalAssistant();
  return <AnswerPanel answer={answer} sources={sources} loading={isLoading} onSubmit={submitQuery} />;
}
```

## 2. Custom hook pattern

All feature state lives in a single domain hook (e.g., `useLegalAssistant`). When adding new state:

- Add the `useState` / `useReducer` slice inside the existing hook rather than creating ad-hoc local state
  in a component.
- Expose only what the component needs — keep internal helpers private inside the hook.
- Async side-effects go in `useCallback`-wrapped handlers, not bare event handlers.

```js
// Inside useLegalAssistant.js
const [strategyPlan, setStrategyPlan] = useState(null);
const [planLoading, setPlanLoading] = useState(false);

const fetchStrategyPlan = useCallback(async (caseDetails) => {
  setPlanLoading(true);
  try {
    const result = await legalAssistantApi.getCaseStrategyPlan(caseDetails);
    setStrategyPlan(result.strategy_plan);
  } finally {
    setPlanLoading(false);
  }
}, []);
```

## 3. Service layer

API calls go through `src/services/legalAssistantApi.js` — never call `httpClient` directly from a
component or hook. When adding a new endpoint:

1. Add a named function to `legalAssistantApi.js`.
2. Map backend response fields to what the UI needs (light transform is fine here).
3. Let errors bubble — the hook handles them.

```js
// legalAssistantApi.js
export const legalAssistantApi = {
  // existing calls …
  getCaseStrategyPlan: async (details) => {
    const data = await httpClient.postJson('/case-strategy-plan', details);
    return data; // { strategy_plan, sources, … }
  },
};
```

## 4. HTTP client

Use `httpClient.postJson(path, body)` for all POST calls. It already handles:
- Base URL resolution
- JSON serialisation / deserialisation
- Request timeouts

Don't add a second fetch/axios instance — extend `httpClient` if new behaviour is needed.

## 5. State shape

Align frontend state field names with the backend response shape (§5 of backend-implement):

| Backend field   | Hook state var   |
|-----------------|------------------|
| `answer`        | `answer`         |
| `sources`       | `sources`        |
| `context`       | `context`        |
| `domains_used`  | `domainsUsed`    |
| `strategy_plan` | `strategyPlan`   |

- Always initialise list fields as `[]`, not `null` — the rendering layer maps over them.
- Always initialise string/object fields as `null`; check for null before rendering.

## 6. Loading & error states

Every async operation needs exactly two companion states: `<feature>Loading` (bool) and
`<feature>Error` (string | null).

- Set loading `true` before the await, `false` in a `finally` block.
- Catch errors, store a human-readable message in the error state, and let the component decide how to display.
- Never leave the UI in a silent broken state — always surface something to the user.

## 7. CSS conventions

- One CSS file per page/component, co-located or in `src/styles/`.
- Use descriptive class names (`.answer-panel`, `.source-list`) — no generic names like `.container2`.
- Avoid inline styles except for dynamic values (e.g., computed widths).
- Don't duplicate layout rules already in `legal-page.css` — extend or add classes.

## 8. Implementation checklist

Before marking a frontend change done:
- [ ] No fetch/API logic in JSX — it's in the hook
- [ ] New state added to the existing domain hook
- [ ] New API call added to `legalAssistantApi.js`
- [ ] Loading and error states handled
- [ ] State field names match backend response shape
- [ ] CSS class names are descriptive and non-duplicated
- [ ] Component renders meaningfully when data is `null` / `[]`
