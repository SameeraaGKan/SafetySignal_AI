/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Brand palette. Reserved status colors (red/amber/green for triage
        // severity) intentionally stay outside this palette — see
        // lib/queueTheme.tsx and the severity badge components.
        brand: {
          baltic: "#22577A",
          "baltic-dark": "#1b4662",
          icy: "#A3D9FF",
          amethyst: "#380036",
          midnight: "#26081C",
          coffee: "#150811",
        },
      },
    },
  },
  plugins: [],
};
