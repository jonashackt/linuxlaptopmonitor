import fs from 'node:fs';
import path from 'node:path';
import { load } from 'js-yaml';

// During the build the working directory is site/, the data lives in the repo root.
// MONITOR_DATA_DIR lets a local preview use a different data directory.
const repoRoot = path.resolve(process.cwd(), '..');
const dataDir = process.env.MONITOR_DATA_DIR ?? path.join(repoRoot, 'data');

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
  // Items stored before the class model have neither field until the next pipeline run.
  classes?: string[];
  kind?: string;
  watchlist: string[];
  first_seen: string;
}

export interface SourceStatus {
  ok: boolean;
  items?: number;
  error?: string;
  last_ok?: string;
}

export interface DeviceClass {
  id: string;
  label: string;
  short: string;
}

export interface FilterDef {
  id: string;
  label: string;
  group: string;
  topics: string[];
}

export interface ItemType {
  id: string;
  label: string;
  chip?: boolean;
}

export interface SiteConfig {
  classes: DeviceClass[];
  filters: FilterDef[];
  types: ItemType[];
}

function readJson<T>(file: string, fallback: T): T {
  const p = path.join(dataDir, file);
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

export function loadSiteConfig(): SiteConfig {
  const raw = fs.readFileSync(path.join(repoRoot, 'config', 'topics.yaml'), 'utf-8');
  const cfg = load(raw) as Partial<SiteConfig>;
  return { classes: cfg.classes ?? [], filters: cfg.filters ?? [], types: cfg.types ?? [] };
}

export function classesOf(item: Item): string[] {
  return item.classes ?? [];
}

// Filter chips (not technology topics) that describe an item, shown in its meta line.
export function labelsFor(item: Item, filters: FilterDef[]): string[] {
  return filters
    .filter((f) => f.group !== 'Topic' && f.topics.some((t) => item.tags.includes(t)))
    .map((f) => f.label);
}

const TZ = 'Europe/Berlin';
const LOCALE = 'en-GB';

export function dayKey(iso: string): string {
  return new Intl.DateTimeFormat('sv-SE', { timeZone: TZ }).format(new Date(iso));
}

export function dayLabel(iso: string): string {
  return new Intl.DateTimeFormat(LOCALE, {
    timeZone: TZ,
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  }).format(new Date(iso));
}

export function timeLabel(iso: string): string {
  return new Intl.DateTimeFormat(LOCALE, {
    timeZone: TZ,
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(iso));
}

export function stamp(iso: string): string {
  return new Intl.DateTimeFormat(LOCALE, {
    timeZone: TZ,
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(iso));
}

export function loadSourceNames(): Record<string, string> {
  const raw = fs.readFileSync(path.join(repoRoot, 'config', 'sources.yaml'), 'utf-8');
  const cfg = load(raw) as { sources?: { id: string; name?: string }[] };
  return Object.fromEntries((cfg.sources ?? []).map((s) => [s.id, s.name || s.id]));
}
