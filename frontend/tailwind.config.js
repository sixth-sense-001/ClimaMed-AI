/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  // Class-based dark mode: the `dark` class is toggled on <html> by ThemeContext.
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#eef7f6",
          100: "#d4ebe8",
          600: "#0f766e",
          700: "#115e59",
          900: "#134e4a",
        },
      },
    },
  },
  plugins: [],
};
