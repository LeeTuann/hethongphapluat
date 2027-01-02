/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        paper: 'rgb(var(--c-paper) / <alpha-value>)',
        surface: {
          DEFAULT: 'rgb(var(--c-surface) / <alpha-value>)',
          alt: 'rgb(var(--c-surface-alt) / <alpha-value>)',
          input: 'rgb(var(--c-surface-input) / <alpha-value>)',
          warm: 'rgb(var(--c-surface-warm) / <alpha-value>)',
          tint: 'rgb(var(--c-surface-tint) / <alpha-value>)',
        },
        hero: 'rgb(var(--c-hero) / <alpha-value>)',
        navy: {
          DEFAULT: 'rgb(var(--c-navy) / <alpha-value>)',
          deep: 'rgb(var(--c-navy-deep) / <alpha-value>)',
          soft: 'rgb(var(--c-navy-soft) / <alpha-value>)',
          btn: 'rgb(var(--c-navy-btn) / <alpha-value>)',
          'btn-hover': 'rgb(var(--c-navy-btn-hover) / <alpha-value>)',
        },
        brass: 'rgb(var(--c-brass) / <alpha-value>)',
        gold: '#d9a441',
        moss: 'rgb(var(--c-moss) / <alpha-value>)',
        burgundy: 'rgb(var(--c-burgundy) / <alpha-value>)',
        line: {
          DEFAULT: 'rgb(var(--c-line) / <alpha-value>)',
          strong: 'rgb(var(--c-line-strong) / <alpha-value>)',
        },
        ink: {
          DEFAULT: 'rgb(var(--c-ink) / <alpha-value>)',
          2: 'rgb(var(--c-ink-2) / <alpha-value>)',
          muted: 'rgb(var(--c-ink-muted) / <alpha-value>)',
        },
      },
      fontFamily: {
        serif: ['"Noto Serif"', 'Cambria', '"Times New Roman"', 'Georgia', 'serif'],
        sans: ['Inter', '"Segoe UI"', 'system-ui', '-apple-system', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
