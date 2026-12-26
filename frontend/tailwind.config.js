/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        jarvis: {
          950: "#020711",
          900: "#07111f",
          800: "#0b1a2d",
          cyan: "#6ae7ff",
          blue: "#278cff",
        },
      },
    },
  },
  plugins: [],
};
