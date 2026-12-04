import fs from 'node:fs';
import path from 'node:path';
import yaml from 'js-yaml';

// Beim Build ist das Arbeitsverzeichnis site/, die Daten liegen im Repo-Root.
const repoRoot = path.resolve(process.cwd(), '..');

export interface Item {
  id: string;
  source: string;
  title: string;
  url: string;
  published: string;
  summary: string;
  category: string;
  tags: string[];
  score: number;
  watchlist: string[];
  first_seen: string;
}

export interface SourceStatus {
  ok: boolean;
  items?: number;
  error?: string;
  last_ok?: string;
}

function readJson<T>(file: string, fallback: T): T {
  const p = path.join(repoRoot, 'data', file);
  return fs.existsSync(p) ? (JSON.parse(fs.readFileSync(p, 'utf-8')) as T) : fallback;
}

export function loadItems(): Item[] {
  return readJson<Item[]>('items.json', []).sort(
    (a, b) => Date.parse(b.published) - Date.parse(a.published),
  );
}

export function loadStatus(): Record<string, SourceStatus> {
  return readJson<{ sources: Record<string, SourceStatus> }>('status.json', { sources: {} })
    .sources;
}

export function loadTopicLabels(): Record<string, string> {
  const raw = fs.readFileSync(path.join(repoRoot, 'config', 'topics.yaml'), 'utf-8');
  const cfg = yaml.load(raw) as { topics: { id: string; label: string }[] };
  return Object.fromEntries(cfg.topics.map((t) => [t.id, t.label]));
}

// Die NPU zählt für die Anzeige zu Local AI.
export function displayTags(item: Item): string[] {
  const tags = new Set(item.tags);
  if (tags.has('npu')) tags.add('local-ai');
  return [...tags];
}

export type Kind = 'tp' | 'fw' | 'ai' | 'pc';

export function kindOf(item: Item): { kind: Kind; abbr: string } {
  const tags = displayTags(item);
  if (tags.includes('thinkpad')) return { kind: 'tp', abbr: 'TP' };
  if (tags.includes('framework')) return { kind: 'fw', abbr: 'FW' };
  if (tags.includes('local-ai')) return { kind: 'ai', abbr: 'AI' };
  return { kind: 'pc', abbr: 'PC' };
}

const TZ = 'Europe/Berlin';

export function dayKey(iso: string): string {
  return new Intl.DateTimeFormat('sv-SE', { timeZone: TZ }).format(new Date(iso));
}

export function dayLabel(iso: string): string {
  return new Intl.DateTimeFormat('de-DE', {
    timeZone: TZ,
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  }).format(new Date(iso));
}

export function timeLabel(iso: string): string {
  return new Intl.DateTimeFormat('de-DE', {
    timeZone: TZ,
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(iso));
}

export function stamp(iso: string): string {
  return new Intl.DateTimeFormat('de-DE', {
    timeZone: TZ,
    day: 'numeric',
    month: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(iso));
}

export function sourceLabel(id: string): string {
  return id.replace(/^notebookcheck-/, 'Notebookcheck ');
}
