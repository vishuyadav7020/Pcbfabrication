import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router";

import { useAuth } from "~/lib/auth";

export const meta = () => [{ title: "Admin · Tamric PCBs" }, { name: "robots", content: "noindex, nofollow" }];

const NAV = [
  { to: "/admin", label: "Dashboard", end: true },
  { to: "/admin/orders", label: "Orders" },
  { to: "/admin/quotes", label: "Manual quotes" },
  { to: "/admin/customers", label: "Customers" },
  { to: "/admin/messages", label: "Messages" },
  { heading: "Operations" },
  { to: "/admin/fabs", label: "Partner fabs" },
  { to: "/admin/couriers", label: "Couriers" },
  { heading: "Pricing & content" },
  { to: "/admin/ratecard", label: "Rate card" },
  { to: "/admin/capabilities", label: "Capabilities" },
  { to: "/admin/holidays", label: "Holidays" },
  { to: "/admin/faqs", label: "FAQ" },
  { to: "/admin/settings", label: "Business details" },
] as const;

export default function AdminLayout() {
  const { user, loading } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [pathname]);

  useEffect(() => {
    if (!loading && !user) navigate(`/login?next=${encodeURIComponent(pathname)}`, { replace: true });
  }, [loading, user, navigate, pathname]);

  if (loading || !user) return <p role="status" className="container-page py-20 text-center text-muted">Loading…</p>;
  if (user.role !== "ADMIN") {
    return (
      <div className="container-page py-20 text-center">
        <h1 className="text-3xl">Staff only</h1>
        <p className="mt-2 text-muted">This area is for Tamric PCBs staff. You're signed in as {user.email}.</p>
        <Link to="/account" className="btn btn-primary mt-6">Go to your dashboard</Link>
      </div>
    );
  }

  const nav = (
    <ul className="space-y-0.5 text-sm">
      {NAV.map((n, i) =>
        "heading" in n ? (
          <li key={i} className="eyebrow px-3 pb-1 pt-4">{n.heading}</li>
        ) : (
          <li key={n.to}>
            <NavLink
              to={n.to}
              end={"end" in n}
              className={({ isActive }) => `block rounded-md px-3 py-2 ${isActive ? "bg-brand text-brand-fg" : "hover:bg-surface-2"}`}
            >
              {n.label}
            </NavLink>
          </li>
        ),
      )}
    </ul>
  );

  return (
    <div className="container-page grid gap-6 py-6 lg:grid-cols-[13rem_1fr]">
      <aside className="lg:sticky lg:top-20 lg:self-start">
        <div className="flex items-center justify-between lg:block">
          <p className="spec text-xs uppercase tracking-widest text-muted">Staff admin</p>
          <button type="button" className="btn btn-outline !min-h-9 lg:hidden" aria-expanded={open} aria-controls="admin-nav" onClick={() => setOpen((o) => !o)}>
            {open ? "Close menu" : "Admin menu"}
          </button>
        </div>
        <nav id="admin-nav" aria-label="Admin" className={`${open ? "block" : "hidden"} mt-2 lg:block`}>{nav}</nav>
      </aside>
      <div className="min-w-0">
        <Outlet />
      </div>
    </div>
  );
}
