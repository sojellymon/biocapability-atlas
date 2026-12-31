import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { defineConfig } from 'vite';

// Each data file's address changes with its contents, so a new build never reads a cached older file.
const version = (f) => {
  const path = new URL(`./public/data/${f}`, import.meta.url);
  return existsSync(path) ? createHash('sha256').update(readFileSync(path)).digest('hex').slice(0, 12) : 'missing';
};
const DATA = Object.fromEntries(['atlas.json', 'countries.geojson'].map((f) => [f, version(f)]));

// Relative base: works at username.github.io/any-repo-name without editing.
export default defineConfig({ base: './', define: { __DATA_VERSION__: JSON.stringify(DATA) }, build: { chunkSizeWarningLimit: 1500 } });
