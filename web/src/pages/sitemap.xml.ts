import type { APIRoute } from 'astro';

export const GET: APIRoute = () => {
  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:xhtml="http://www.w3.org/1999/xhtml">
  <url>
    <loc>https://cvelio.durazno.org/</loc>
    <xhtml:link rel="alternate" hreflang="en" href="https://cvelio.durazno.org/" />
    <xhtml:link rel="alternate" hreflang="es" href="https://cvelio.durazno.org/es/" />
    <xhtml:link rel="alternate" hreflang="x-default" href="https://cvelio.durazno.org/" />
  </url>
  <url>
    <loc>https://cvelio.durazno.org/es/</loc>
    <xhtml:link rel="alternate" hreflang="en" href="https://cvelio.durazno.org/" />
    <xhtml:link rel="alternate" hreflang="es" href="https://cvelio.durazno.org/es/" />
    <xhtml:link rel="alternate" hreflang="x-default" href="https://cvelio.durazno.org/" />
  </url>
</urlset>
`;
  return new Response(xml, {
    headers: { 'Content-Type': 'application/xml; charset=utf-8' },
  });
};
