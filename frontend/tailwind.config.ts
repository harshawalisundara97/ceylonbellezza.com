import type { Config } from "tailwindcss";

const channel = (name: string) => `rgb(var(--color-${name}) / <alpha-value>)`;

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: channel("bg"),
        surface: channel("surface"),
        card: channel("card"),
        ink: channel("ink"),
        taupe: channel("taupe"),
        hairline: channel("hairline"),
        line: channel("line"),
        forest: channel("forest"),
        accent: {
          DEFAULT: channel("accent"),
          light: channel("accent-light"),
        },
        champagne: {
          DEFAULT: channel("champagne"),
          light: channel("champagne-light"),
          dark: channel("champagne-dark"),
        },
        success: { DEFAULT: channel("success"), light: channel("success-light") },
        warning: { DEFAULT: channel("warning"), light: channel("warning-light") },
        danger: { DEFAULT: channel("danger"), light: channel("danger-light") },
        info: { DEFAULT: channel("info"), light: channel("info-light") },
        charcoal: channel("charcoal"),
      },
      borderRadius: {
        sm: "var(--radius-sm)",
        md: "var(--radius-md)",
        lg: "var(--radius-lg)",
        xl: "var(--radius-xl)",
        pill: "var(--radius-pill)",
      },
      boxShadow: {
        xs: "var(--shadow-xs)",
        sm: "var(--shadow-sm)",
        md: "var(--shadow-md)",
        lg: "var(--shadow-lg)",
        floating: "var(--shadow-floating)",
      },
      fontFamily: {
        serif: ["var(--font-display)", "Georgia", "serif"],
        sans: ["var(--font-body)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      fontSize: {
        "2xs": ["0.6875rem", { lineHeight: "1rem" }],
      },
      keyframes: {
        shimmer: {
          "0%": { backgroundPosition: "-400px 0" },
          "100%": { backgroundPosition: "400px 0" },
        },
      },
      animation: {
        shimmer: "shimmer 1.4s linear infinite",
      },
    },
  },
  plugins: [],
};

export default config;
