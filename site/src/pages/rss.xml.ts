import rss from '@astrojs/rss';
import type { APIContext } from 'astro';
import { loadItems } from '../lib/data';

export function GET(context: APIContext) {
  return rss({
    title: 'Laptop-Monitor',
    description: 'ThinkPads mit Fingerabdrucksensor, Framework-Laptops und Local-AI-Hardware für Linux',
    site: new URL(import.meta.env.BASE_URL, context.site),
    items: loadItems()
      .slice(0, 50)
      .map((item) => ({
        title: item.title,
        link: item.url,
        pubDate: new Date(item.published),
        description: item.summary,
        categories: item.tags,
      })),
  });
}
