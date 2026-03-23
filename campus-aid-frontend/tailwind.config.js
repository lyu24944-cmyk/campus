/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,js}'],
  theme: {
    extend: {
      colors: {
        primary: { DEFAULT: '#6366f1', dark: '#4f46e5', light: '#818cf8' },
        accent:  { DEFAULT: '#f59e0b', dark: '#d97706' },
        surface: { DEFAULT: '#1e1b4b', card: '#2e2a6e', input: '#3b3580' },
      },
    },
  },
  plugins: [],
};
