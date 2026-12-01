import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In dev, Vite forwards /api to the Python server started by `connect-sim ver`.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { "/api": "http://127.0.0.1:8765" },
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
});
