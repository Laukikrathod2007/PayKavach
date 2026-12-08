import js from "@eslint/js";
import react from "eslint-plugin-react";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";

const browser = Object.fromEntries(
  [
    "window", "document", "navigator", "localStorage", "sessionStorage", "console", "fetch",
    "setTimeout", "clearTimeout", "setInterval", "clearInterval", "requestAnimationFrame",
    "cancelAnimationFrame", "URL", "URLSearchParams", "FormData", "Blob", "File", "FileReader",
    "WebSocket", "EventSource", "AbortController", "MediaRecorder", "AudioContext", "Audio",
    "ResizeObserver", "IntersectionObserver", "MutationObserver", "performance", "location",
    "history", "alert", "confirm", "getComputedStyle", "matchMedia", "CustomEvent", "Event",
    "HTMLElement", "TextEncoder", "TextDecoder", "Image", "btoa", "atob", "crypto",
    "queueMicrotask", "structuredClone", "speechSynthesis", "SpeechSynthesisUtterance",
    "webkitSpeechRecognition", "SpeechRecognition", "WebGLRenderingContext", "devicePixelRatio",
  ].map((name) => [name, "readonly"]),
);

export default [
  { ignores: ["dist/**", "node_modules/**"] },
  js.configs.recommended,
  {
    files: ["**/*.{js,jsx}"],
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "module",
      globals: browser,
      parserOptions: { ecmaFeatures: { jsx: true } },
    },
    settings: { react: { version: "18.3" } },
    plugins: { react, "react-hooks": reactHooks, "react-refresh": reactRefresh },
    rules: {
      ...react.configs.recommended.rules,
      ...reactHooks.configs.recommended.rules,
      "react/react-in-jsx-scope": "off",
      "react/prop-types": "off",
      "react-refresh/only-export-components": ["warn", { allowConstantExport: true }],
    },
  },
  {
    files: ["*.config.js", "vite.config.js", "tailwind.config.js", "postcss.config.js"],
    languageOptions: { globals: { process: "readonly", __dirname: "readonly", module: "readonly", require: "readonly" } },
  },
];
