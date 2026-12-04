import { Outlet } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { useLegalAssistant } from "./hooks/useLegalAssistant";

export function App() {
  // Held here (not in a page) so the question history survives navigating between pages.
  const assistant = useLegalAssistant();

  return (
    <AppShell>
      <Outlet context={assistant} />
    </AppShell>
  );
}
