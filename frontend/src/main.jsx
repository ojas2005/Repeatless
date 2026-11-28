import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import "@fontsource-variable/inter";
import "@fontsource-variable/manrope";
import "@radix-ui/colors/slate.css";
import "@radix-ui/colors/iris.css";
import "@radix-ui/colors/jade.css";
import "@radix-ui/colors/amber.css";
import "./styles.css";
createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
