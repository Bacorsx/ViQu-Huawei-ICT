import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath, URL } from "node:url";

// En desarrollo (npm run dev) la API del servidor Medallón corre aparte en :8000 (uvicorn central.api:app).
// En producción FastAPI sirve este build (dist/) en la misma URL que la API.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: "./",
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8000" } },
  build: {
    outDir: "dist",
    emptyOutDir: true,
    chunkSizeWarningLimit: 1600,
    rollupOptions: {
      output: {
        manualChunks: { mapa: ["maplibre-gl"], graficos: ["echarts"], tablas: ["@tanstack/react-table"] },
      },
    },
  },
});
