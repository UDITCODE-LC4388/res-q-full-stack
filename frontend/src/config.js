const isLocal =
  typeof window !== "undefined" &&
  (window.location.hostname === "127.0.0.1" || window.location.hostname === "localhost");

export const API_BASE =
  import.meta.env.VITE_API_BASE ||
  (isLocal ? "http://127.0.0.1:8000" : "https://res-q-full-stack-uhb2.onrender.com");

export const WS_URL =
  import.meta.env.VITE_WS_URL ||
  `${API_BASE.replace(/^http/, "ws")}/ws/console`;

export const HARDWARE_APP_URL = isLocal
  ? "http://127.0.0.1:5174/"
  : `${import.meta.env.BASE_URL}hardware/`;
