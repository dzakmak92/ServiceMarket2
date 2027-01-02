import React from "react";
import ReactDOM from "react-dom/client";
import "@fontsource-variable/inter";
import "@fontsource-variable/bricolage-grotesque/opsz.css";
import "@/index.css";
import "@/lib/businessTime";
import "@/lib/viewport";
import App from "@/App";
import { apiBase } from "@/api/client";
import { installErrorReporting } from "@/lib/errorReport";

// Uncaught errors and unhandled rejections go to /api/client-errors
// (lib/errorReport.js); render crashes come through the ErrorBoundary.
installErrorReporting(apiBase);

const root = ReactDOM.createRoot(document.getElementById("root"));
root.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
