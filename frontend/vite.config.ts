import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    watch: {
      // Windows host -> Docker Desktop bind mounts don't reliably forward native
      // fs change events into the container, so chokidar's default watcher misses
      // edits. Polling guarantees changes are picked up (at a small CPU cost).
      usePolling: true,
      interval: 300,
    },
  },
});
