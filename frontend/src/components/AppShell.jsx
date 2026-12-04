import { Navbar } from "./Navbar";

export function AppShell({ children }) {
  return (
    <div className="page-bg">
      <div className="orb orb-left" aria-hidden="true" />
      <div className="orb orb-right" aria-hidden="true" />
      <Navbar />
      <main className="layout">{children}</main>
    </div>
  );
}