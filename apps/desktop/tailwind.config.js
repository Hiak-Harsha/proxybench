/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        serif: ['"Newsreader"', "Georgia", "serif"],
        sans: ['"Plus Jakarta Sans"', "-apple-system", "BlinkMacSystemFont", '"Segoe UI"', "sans-serif"],
        mono: ['"JetBrains Mono"', '"Cascadia Code"', "ui-monospace", "monospace"],
      },
      colors: {
        canvas: "var(--nexus-canvas)",
        surface: "var(--nexus-surface)",
        "surface-muted": "var(--nexus-elevated)",
        ink: "var(--nexus-ink)",
        "ink-muted": "var(--nexus-ink-2)",
        line: "var(--nexus-border)",
        accent: "var(--nexus-accent)",
        "accent-hover": "var(--nexus-ink)",
        "accent-soft": "var(--nexus-accent-soft)",
        success: "var(--nexus-green)",
        warning: "var(--nexus-amber)",
        danger: "var(--nexus-red)",
      },
      borderRadius: {
        card: "16px",
        control: "12px",
      },
    },
  },
  plugins: [],
};
