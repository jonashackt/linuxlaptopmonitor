import rss from '@astrojs/rss';
import type { APIContext } from 'astro';
import { classesOf, loadItems } from '../lib/data';

export function GET(context: APIContext) {
  return rss({
    title: 'Monitor for Linux & Local AI Hardware',
    description: 'News about Linux laptops and local AI workstations',
    site: new URL(import.meta.env.BASE_URL, context.site),
    items: loadItems()
      .slice(0, 50)
      .map((item) => ({
        title: item.title,
        link: item.url,
        pubDate: new Date(item.published),
        description: item.summary,
        categories: [...item.tags, ...classesOf(item), ...(item.kind ? [item.kind] : [])],
      })),
  });
}
