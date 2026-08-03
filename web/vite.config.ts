import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// 3Dmol is heavy and lazy-loaded; keep it in its own chunk so the initial
// diagnostic shell stays small and the viewer only downloads on demand.
export default defineConfig({
  base: process.env.CHECKER_BASE ?? "/",
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
      // The local file dependency is generated immediately before each build.
      // Resolve it directly so Bun's package cache cannot retain an older WASM
      // binary while the generated JS/types have already changed.
      "@constraintguard/wasm": fileURLToPath(
        new URL("../crates/constraintguard-wasm/pkg/wasm.js", import.meta.url),
      ),
    },
  },
  build: {
    target: "es2022",
    sourcemap: false,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("node_modules/3dmol")) return "molviewer";
          return undefined;
        },
      },
    },
  },
});
