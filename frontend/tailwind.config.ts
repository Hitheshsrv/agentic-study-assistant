import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        ink: {
          950: "#0B0E14",
          900: "#12161F",
          800: "#1B2130",
          700: "#262E42",
          600: "#3A4460",
          500: "#5A6584",
          400: "#8890A8",
          300: "#B8BECE",
          100: "#EDEFF4",
        },
        signal: {
          DEFAULT: "#5FD4C4",
          dim: "#2E7A6E",
        },
        amber: {
          DEFAULT: "#E8A23D",
        },
      },
      fontFamily: {
        display: ["var(--font-display)", "ui-serif", "Georgia", "serif"],
        body: ["var(--font-body)", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      borderRadius: {
        sm: "6px",
        md: "10px",
        lg: "14px",
      },
      keyframes: {
        pulse_dot: {
          "0%, 100%": { opacity: "0.3" },
          "50%": { opacity: "1" },
        },
        rise: {
          from: { opacity: "0", transform: "translateY(4px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        pulse_dot: "pulse_dot 1.2s ease-in-out infinite",
        rise: "rise 0.2s ease-out",
      },
    },
  },
  plugins: [],
};

export default config;
