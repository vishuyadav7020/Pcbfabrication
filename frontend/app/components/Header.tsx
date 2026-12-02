import { useEffect, useState } from "react";
import { Link, NavLink, useLocation } from "react-router";

import { useAuth } from "~/lib/auth";

import { ThemeToggle } from "./ThemeToggle";

const NAV = [
  { to: "/3d-printing", label: "3D printing" },
  { to: "/capabilities", label: "Capabilities" },
  { to: "/how-it-works", label: "How it works" },
  { to: "/faq", label: "FAQ" },
  { to: "/contact", label: "Contact" },
];

export function Logo() {
  return (
    <span className="flex items-center gap-2 font-display text-xl font-bold tracking-tight">
      <img src="/favicon.svg" alt="" width="28" height="28" />
      <span>
        Laminix<span className="text-accent-text">PCB</span>
      </span>
    </span>
  );
}

export function Header() {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  const { user } = useAuth();
  const account = user
    ? user.role === "ADMIN" ? { to: "/admin", label: "Admin" } : { to: "/account", label: "Dashboard" }
    : { to: `/login${pathname.startsWith("/login") ? "" : `?next=${encodeURIComponent(pathname)}`}`, label: "Sign in" };
  useEffect(() => setOpen(false), [pathname]);

  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `rounded-md px-3 py-2 font-medium hover:text-accent-text ${isActive ? "text-accent-text" : "text-fg"}`;

  return (
    <header className="sticky top-0 z-40 border-b border-line bg-bg/90 backdrop-blur">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-surface focus:px-3 focus:py-2">
        Skip to content
      </a>
      <div className="container-page flex h-16 items-center justify-between gap-3">
        <Link to="/" aria-label="LaminixPCB home">
          <Logo />
        </Link>
        <nav aria-label="Main" className="hidden items-center gap-1 md:flex">
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} className={linkClass}>
              {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="flex items-center gap-2">
          <ThemeToggle />
          <NavLink to={account.to} className="hidden rounded-md px-3 py-2 font-medium hover:text-accent-text md:inline-block">
            {account.label}
          </NavLink>
          <Link to="/quote" className="btn btn-primary hidden sm:inline-flex">
            Get a quote
          </Link>
          <button
            type="button"
            className="btn btn-outline !min-h-10 !px-3 md:hidden"
            aria-expanded={open}
            aria-controls="mobile-nav"
            onClick={() => setOpen((o) => !o)}
          >
            <span className="sr-only">{open ? "Close menu" : "Open menu"}</span>
            <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2">
              {open ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 7h16M4 12h16M4 17h16" />}
            </svg>
          </button>
        </div>
      </div>
      {open && (
        <nav id="mobile-nav" aria-label="Mobile" className="border-t border-line bg-bg md:hidden">
          <div className="container-page flex flex-col py-2">
            {NAV.map((n) => (
              <NavLink key={n.to} to={n.to} className={linkClass}>
                {n.label}
              </NavLink>
            ))}
            <NavLink to={account.to} className={linkClass}>
              {account.label}
            </NavLink>
            <Link to="/quote" className="btn btn-primary my-2">
              Get a quote
            </Link>
          </div>
        </nav>
      )}
    </header>
  );
}
