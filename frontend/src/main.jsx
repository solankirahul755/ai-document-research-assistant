import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import App from "./App.jsx";

const container = document.getElementById("root");

function showFatal(message) {
  if (!container) {
    return;
  }

  container.innerHTML = "";

  const box = document.createElement("div");
  box.style.cssText = [
    "max-width:640px",
    "margin:14vh auto",
    "padding:22px 24px",
    "border:1px solid #fecaca",
    "border-radius:14px",
    "background:#fef2f2",
    "color:#7f1d1d",
    "font:14px/1.65 'Segoe UI', system-ui, sans-serif",
  ].join(";");

  const title = document.createElement("strong");
  title.textContent = "The app could not start";
  title.style.cssText = "display:block;margin-bottom:8px;font-size:15px";

  const detail = document.createElement("p");
  detail.style.margin = "0";
  detail.textContent = message;

  const hint = document.createElement("p");
  hint.style.cssText = "margin:10px 0 0;color:#991b1b";
  hint.innerHTML =
    "Open the browser console (F12) for details, then reload " +
    "<code>http://127.0.0.1:8000</code>.";

  box.append(title, detail, hint);
  container.append(box);
}

if (container) {
  try {
    createRoot(container).render(
      <StrictMode>
        <App />
      </StrictMode>,
    );
  } catch (error) {
    showFatal(error?.message || String(error));
  }
}
