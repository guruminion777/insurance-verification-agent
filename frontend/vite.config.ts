import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Proxies /verify to the FastAPI backend so the browser does not need CORS during local dev.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/verify": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
});
