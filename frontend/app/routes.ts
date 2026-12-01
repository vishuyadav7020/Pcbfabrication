import { index, route, type RouteConfig } from "@react-router/dev/routes";

export default [
  index("routes/home.tsx"),
  route("quote", "routes/quote.tsx"),
  route("quote/saved/:id", "routes/quote-saved.tsx"),
  route("login", "routes/login.tsx"),
  route("checkout/:quoteId", "routes/checkout.tsx"),
  route("account", "routes/account.tsx"),
  route("account/orders/:ref", "routes/account-order.tsx"),
  route("capabilities", "routes/capabilities.tsx"),
  route("how-it-works", "routes/how-it-works.tsx"),
  route("faq", "routes/faq.tsx"),
  route("contact", "routes/contact.tsx"),
  route("legal/:doc", "routes/legal.tsx"),
  route("*", "routes/not-found.tsx"),
] satisfies RouteConfig;
