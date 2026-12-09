import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./app/tema.css";
import { App } from "./app/App";
import { iniciarTraductor } from "./app/traductor";

iniciarTraductor();

createRoot(document.getElementById("raiz")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
