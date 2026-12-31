import { defineConfig } from 'vite';
// Relative base: works at username.github.io/any-repo-name without editing.
export default defineConfig({ base: './', build: { chunkSizeWarningLimit: 1500 } });
