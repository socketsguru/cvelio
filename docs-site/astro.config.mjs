import { globSync } from 'node:fs';
import { unified } from '@astrojs/markdown-remark';
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import { renderMermaidSVG } from 'beautiful-mermaid';
import { visit } from 'unist-util-visit';
import navigation from '../docs/docs.json' with { type: 'json' };

function mermaidDiagrams() {
  return (tree) => {
    visit(tree, 'code', (node, index, parent) => {
      if (node.lang !== 'mermaid') return;
      const svg = renderMermaidSVG(node.value, {
        bg: '#13161C',
        fg: '#F4F1EA',
        line: '#64748B',
        accent: '#E58A96',
        muted: '#CBD5E1',
        surface: '#1C212B',
        border: '#384152',
        nodeSpacing: 34,
        layerSpacing: 46,
        padding: 32,
      });
      parent.children[index] = {
        type: 'paragraph',
        children: [{
          type: 'image',
          alt: node.meta || 'Architecture diagram',
          url: 'data:image/svg+xml;base64,' + Buffer.from(svg).toString('base64'),
        }],
      };
    });
  };
}

const groups = navigation.navigation.groups.map(({ group, group_es, pages }) => ({
  label: group,
  translations: group_es ? { es: group_es } : undefined,
  items: pages.map((slug) => ({ slug })),
}));

const known = new Set(groups.flatMap(({ items }) => items.map(({ slug }) => slug)));
const extra = globSync('*.md', { cwd: new URL('../docs/', import.meta.url) })
  .map((path) => path.slice(0, -3))
  .filter((slug) => slug !== 'index' && !known.has(slug))
  .sort();

export default defineConfig({
  site: 'https://docs.cvelio.durazno.org',
  markdown: { processor: unified({ remarkPlugins: [mermaidDiagrams] }) },
  integrations: [starlight({
    title: 'Cvelio Docs',
    favicon: '/favicon.svg',
    defaultLocale: 'root',
    locales: {
      root: { label: 'English', lang: 'en' },
      es: { label: 'Español', lang: 'es' },
    },
    social: [
      { icon: 'github', label: 'GitHub', href: 'https://github.com/socketsguru/cvelio' },
    ],
    customCss: ['./src/theme.css'],
    sidebar: [
      { slug: 'index', label: 'Overview', translations: { es: 'Introducción' } },
      ...groups,
      ...extra.map((slug) => ({ slug })),
      {
        label: 'cvelio.durazno.org ↗',
        link: 'https://cvelio.durazno.org',
        attrs: { target: '_blank', rel: 'noopener noreferrer' },
      },
    ],
  })],
});
