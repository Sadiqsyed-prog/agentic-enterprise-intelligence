/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}", "../../02_tests/frontend/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        display: ['"Space Grotesk"', '"Plus Jakarta Sans"', "system-ui", "sans-serif"],
        sans: ['"Plus Jakarta Sans"', "system-ui", "-apple-system", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        canvas: "var(--bg-canvas)",
        surface: "var(--bg-surface)",
        subtle: "var(--bg-subtle)",
        recessed: "var(--bg-recessed)",
        edge: "var(--border-stone)",
        "edge-strong": "var(--border-strong)",
        ink: {
          DEFAULT: "var(--ink-primary)",
          muted: "var(--ink-secondary)",
          faint: "var(--ink-muted)",
        },
        rail: {
          DEFAULT: "var(--rail-bg)",
          surface: "var(--rail-surface)",
          edge: "var(--rail-border)",
          accent: "var(--rail-accent)",
          ink: "var(--rail-ink)",
          muted: "var(--rail-ink-muted)",
        },
        brand: {
          DEFAULT: "var(--accent)",
          hover: "var(--accent-hover)",
          soft: "var(--accent-soft)",
          edge: "var(--accent-border)",
        },
        "on-brand": "var(--on-brand)",
      },
    },
  },
  plugins: [],
};
