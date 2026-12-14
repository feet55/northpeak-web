/** NorthPeak Staffing – Tailwind config (design: Alpine Editorial & Boutique Hospitality) */
module.exports = {
  content: ['../../site/**/*.html', '../../source/templates/**/*.html', '../../source/assets/js/**/*.js', '../../source/404.html'],
  theme: {
    extend: {
      fontFamily: {
        // one typeface for the whole site, set centrally in input.css (--font)
        sans: ['var(--font)'],
        serif: ['var(--font)'],
      },
      colors: {
        navy: { DEFAULT: '#0A1E30', light: '#132F4C', dark: '#061421' },
        copper: { DEFAULT: '#D96B38', hover: '#C05626', soft: '#FDF1EB' },
        alabaster: '#F7F6F2',
        ice: '#EDF3F8',
        slateMuted: '#4B5C6B',
        borderSubtle: '#E5E9EF',
      },
      boxShadow: {
        soft: '0 10px 30px -10px rgba(10, 30, 48, 0.08)',
        card: '0 4px 20px -2px rgba(10, 30, 48, 0.05)',
        elevated: '0 20px 50px -12px rgba(10, 30, 48, 0.16)',
      },
    },
  },
  plugins: [],
};
