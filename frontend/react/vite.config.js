import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  build: {
    outDir: "dist",
    emptyOutDir: true,
    // The security policy allows only files from this server, so nothing is inlined.
    assetsInlineLimit: 0,
  },
  server: {
    port: 5173,
    // During development, forward API calls to the running backend.
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
