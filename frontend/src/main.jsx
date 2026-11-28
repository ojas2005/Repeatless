import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import "@fontsource-variable/inter";
import "@fontsource-variable/manrope";
import "@radix-ui/colors/sand.css";
import "@radix-ui/colors/teal.css";
import "@radix-ui/colors/jade.css";
import "@radix-ui/colors/amber.css";
import "@radix-ui/colors/sand-dark.css";
import "@radix-ui/colors/teal-dark.css";
import "@radix-ui/colors/jade-dark.css";
import "@radix-ui/colors/amber-dark.css";
import "./styles.css";
import { initializeTheme } from "./lib/theme";
initializeTheme();
createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
