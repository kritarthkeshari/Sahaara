import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import App from "./App";
// The fonts are part of the app, so opening it sends nothing to a font service. Poppins is
// for headings, and for Hindi, which Inter doesn't have.
import "@fontsource-variable/inter";
import "@fontsource/poppins/devanagari-400.css";
import "@fontsource/poppins/500.css";
import "@fontsource/poppins/600.css";
import "./styles/index.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>,
);
