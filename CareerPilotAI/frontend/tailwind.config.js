/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: { 950: "#050d17", 900: "#08131f", 800: "#0d1d2e", 700: "#142a40", 600: "#1d3a55" },
        emerald: { 400: "#34d399", 500: "#10b981", 600: "#059669" },
        teal: { 400: "#2dd4bf", 500: "#14b8a6" },
      },
      fontFamily: { sans: ["Manrope", "system-ui", "sans-serif"] },
      keyframes: {
        rise: { "0%": { opacity: 0, transform: "translateY(10px)" }, "100%": { opacity: 1, transform: "none" } },
        pop: { "0%": { transform: "scale(.96)" }, "100%": { transform: "scale(1)" } },
      },
      animation: { rise: "rise .35s ease-out both", pop: ".15s ease-out" },
    },
  },
  plugins: [],
};
