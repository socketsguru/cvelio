import { defineConfig } from 'astro/config';

export default defineConfig({
  site: 'https://cvelio.durazno.org',
  output: 'static',
  compressHTML: true,
  i18n: {
    defaultLocale: 'en',
    locales: ['en', 'es'],
    routing: {
      prefixDefaultLocale: false,
    },
  },
});
