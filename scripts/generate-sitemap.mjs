// Writes sitemap.xml from the list of pages Angular prerendered. Runs after `npm run build`.
import { readFile, writeFile } from 'node:fs/promises';

const SITE_URL = 'http://phoenixcounselling.in';
const dist = new URL('../dist/phoenix/', import.meta.url);

const { routes } = JSON.parse(await readFile(new URL('prerendered-routes.json', dist), 'utf8'));
const urls = Object.keys(routes)
  .sort()
  .map((route) => `  <url>\n    <loc>${SITE_URL}${route}</loc>\n  </url>`);

await writeFile(
  new URL('browser/sitemap.xml', dist),
  `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.join('\n')}\n</urlset>\n`,
);
console.log(`sitemap.xml: ${urls.length} pages`);
