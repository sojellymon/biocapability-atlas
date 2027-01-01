import { createHash } from 'node:crypto';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { defineConfig } from 'vite';

// Each data file's address changes with its contents, so a new build never reads a cached older file.
const version = (f) => {
  const path = new URL(`./public/data/${f}`, import.meta.url);
  return existsSync(path) ? createHash('sha256').update(readFileSync(path)).digest('hex').slice(0, 12) : 'missing';
};
// Country files and look-ups share one version per folder.
const folder = (name) => {
  const path = new URL(`./public/data/${name}/`, import.meta.url), all = createHash('sha256');
  if (!existsSync(path)) return 'missing';
  for (const f of readdirSync(path).sort()) all.update(f).update(readFileSync(new URL(f, path)));
  return all.digest('hex').slice(0, 12);
};
const DATA = { ...Object.fromEntries(['atlas.json', 'shapes.json'].map((f) => [f, version(f)])), country: folder('country'), index: folder('index'), company: folder('company'), medicine: folder('medicine'), download: folder('download') };

// Relative base: works at username.github.io/any-repo-name without editing.
export default defineConfig({ base: './', define: { __DATA_VERSION__: JSON.stringify(DATA) }, build: { chunkSizeWarningLimit: 1500 } });
