/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'Segoe UI', 'Roboto', 'Helvetica', 'Arial', 'sans-serif'],
        serif: ['"Noto Serif"', 'Georgia', 'serif'],
      },
      colors: {
        navy: {
          DEFAULT: '#1c2c4e',
          hero: '#1b2a4a',
          chip: '#2a3a5c',
        },
        ivory: '#f7f8f3',
        gold: {
          DEFAULT: '#d9a441',
          dark: '#a9761f',
          deep: '#80571e',
        },
      },
    },
  },
  plugins: [],
};
