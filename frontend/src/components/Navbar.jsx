import { NavLink } from "react-router-dom";

const NAV_LINKS = [
  { to: "/", label: "Legal Research", end: true },
  { to: "/history", label: "History" },
];

export function Navbar() {
  return (
    <header className="navbar">
      <div className="navbar-brand">
        <span className="brand-icon" aria-hidden="true">⚖️</span>
        <span className="brand-name">OmniCounsel</span>
      </div>
      <nav className="navbar-links" aria-label="Main navigation">
        {NAV_LINKS.map(({ to, label, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              isActive ? "nav-link nav-link--active" : "nav-link"
            }
          >
            {label}
          </NavLink>
        ))}
      </nav>
    </header>
  );
}
