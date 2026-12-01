import type { ReactNode } from "react";
import { isRouteErrorResponse, Link, Links, Meta, Outlet, Scripts, ScrollRestoration } from "react-router";

import type { Route } from "./+types/root";
import "./app.css";
import { Footer } from "./components/Footer";
import { Header } from "./components/Header";
import { themeInitScript } from "./components/ThemeToggle";
import { AuthProvider } from "./lib/auth";
import { SEED_SITE, type Site } from "./lib/seed";
import { useLive } from "./lib/useLive";

export const links: Route.LinksFunction = () => [
  { rel: "icon", href: "/favicon.svg", type: "image/svg+xml" },
  { rel: "preconnect", href: "https://fonts.googleapis.com" },
  { rel: "preconnect", href: "https://fonts.gstatic.com", crossOrigin: "anonymous" },
  {
    rel: "stylesheet",
    href: "https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans+Condensed:wght@600;700&family=IBM+Plex+Sans:wght@400;500;600&display=swap",
  },
];

export function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en-IN">
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <meta name="theme-color" content="#1d4f35" />
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
        <Meta />
        <Links />
      </head>
      <body className="min-h-screen">
        {children}
        <ScrollRestoration />
        <Scripts />
      </body>
    </html>
  );
}

export default function App() {
  const { data: site } = useLive<Site>("/api/site/", SEED_SITE);
  return (
    <AuthProvider>
      <Header />
      <main id="main">
        <Outlet context={{ site }} />
      </main>
      <Footer site={site} />
    </AuthProvider>
  );
}

export function HydrateFallback() {
  return (
    <div className="container-page py-24 text-center text-muted" role="status">
      Loading…
    </div>
  );
}

export function ErrorBoundary({ error }: Route.ErrorBoundaryProps) {
  const notFound = isRouteErrorResponse(error) && error.status === 404;
  return (
    <AuthProvider>
      <Header />
      <main id="main" className="container-page py-24 text-center">
        <p className="eyebrow">{notFound ? "Error 404" : "Something went wrong"}</p>
        <h1 className="mt-2 text-4xl">{notFound ? "This page isn't on the board" : "We hit a snag"}</h1>
        <p className="mx-auto mt-3 max-w-md text-muted">
          {notFound
            ? "The link may be old or mistyped. Try the home page or get a quote."
            : "Please refresh the page. If it keeps happening, contact us and we'll sort it out."}
        </p>
        <div className="mt-6 flex justify-center gap-3">
          <Link className="btn btn-primary" to="/">Home</Link>
          <Link className="btn btn-outline" to="/contact">Contact us</Link>
        </div>
      </main>
    </AuthProvider>
  );
}
