# Frontend Skills

This document captures the current frontend capabilities, architecture decisions, and recommended extension points for the LawAssistant React application.

## Core Stack

- React 18 for UI rendering
- React Router v6 for client-side navigation
- Vite 5 for dev server and production build
- Plain CSS with design tokens for styling

## Project Structure

```
frontend/
├── index.html
├── vite.config.js
├── package.json
├── .env.example
└── src/
    ├── main.jsx              # App entry point
    ├── App.jsx               # Root layout wrapper
    ├── app/
    │   └── router.jsx        # All routes defined here
    ├── components/           # Reusable, page-agnostic UI components
    │   ├── AppShell.jsx      # Page background, layout container
    │   ├── QueryForm.jsx     # Legal question input form
    │   └── AnswerPanel.jsx   # Answer, sources, and context display
    ├── hooks/                # Custom React hooks (logic, state)
    │   └── useLegalAssistant.js
    ├── pages/                # One file per route/feature page
    │   └── LegalResearchPage.jsx
    ├── services/             # API communication layer
    │   ├── httpClient.js     # Fetch wrapper with timeout and error handling
    │   └── legalAssistantApi.js
    └── styles/
        ├── tokens.css        # CSS custom properties (colors, fonts, shadows)
        ├── global.css        # Base reset and layout styles
        └── legal-page.css    # Page and component scoped styles
```

## Architecture Decisions

### Pages vs Components

- Pages live in `pages/` and map 1:1 to routes.
- Components in `components/` are reusable across multiple pages.
- Pages own layout and pass data to components via props.

### Hooks

- Business logic and API state live in hooks, not in page files.
- Each feature gets its own hook (e.g., `useLegalAssistant`).
- Hooks return state values and handler functions only — no JSX.

### Service Layer

- `httpClient.js` handles raw fetch, headers, timeout, and HTTP error parsing.
- Feature-specific API functions (e.g., `askAgent`) live in their own service file.
- Components and hooks never call `fetch` directly.

### Routing

- All routes are defined in `src/app/router.jsx`.
- `App.jsx` provides the shared layout shell via React Router `Outlet`.
- Adding a new page = add a file in `pages/` + one entry in `router.jsx`.

### Styling

- `tokens.css` defines all design system variables.
- No CSS-in-JS or UI library dependency — easy to swap.
- Scoped CSS files per page avoid global style conflicts.

## Current Capability

### Page: Legal Research (/)

- Text area for entering law-related questions (IPC sections, legal procedures, etc.)
- Submits question to backend POST /ask
- Displays:
  - Generated answer
  - Source documents (when returned)
  - Domain badges for the knowledge bases used
- Handles loading state, empty state, and API errors

## Environment Variables

- VITE_API_BASE_URL — base URL of the backend API (default: http://localhost:8000)

Copy `.env.example` to `.env` and adjust as needed.

## Local Dev Skill

From the `frontend/` directory:

- Install dependencies:
  - npm install
- Start dev server:
  - npm run dev
  - Open http://localhost:5173
- Production build:
  - npm run build
- Preview production build:
  - npm run preview

## Extending the Frontend

### Adding a New Page

1. Create `src/pages/NewPage.jsx`
2. Add a route entry in `src/app/router.jsx`
3. Add navigation link in `AppShell.jsx` if a nav bar is introduced

### Adding a New API Call

1. Add a function in `src/services/<feature>Api.js` (or create a new service file)
2. Add a custom hook in `src/hooks/use<Feature>.js`
3. Use the hook in the relevant page

### Adding Global Navigation

- Extend `AppShell.jsx` with a `<nav>` element
- Use React Router `<NavLink>` for active-state styling

### Adding Shared State (future)

- If pages need shared state, introduce React Context in `src/app/`
- For complex state, add Zustand or Redux Toolkit under `src/store/`

## Operational Troubleshooting

### localhost:5173 unreachable

- Dev server is not running. Start it with `npm run dev` from the `frontend/` directory.
- Ensure you are inside the `frontend/` folder, not the project root.

### CORS errors in browser console

- Backend must allow the frontend origin.
- Check `FRONTEND_ORIGINS` env var in backend `.env`.
- Default allowed: http://localhost:5173 and http://localhost:3000.

### API calls fail silently

- Check browser DevTools Network tab for the actual HTTP status.
- Verify `VITE_API_BASE_URL` in `.env` matches the running backend port.
- Ensure backend is running before submitting questions.

## Notes

- Google Fonts (Sora, Manrope) are loaded via CDN in `global.css`. Use local fonts for offline or production environments.
- The production build output goes to `frontend/dist/` and can be served by any static host.
