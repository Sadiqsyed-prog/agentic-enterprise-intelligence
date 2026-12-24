import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";

const nm = (pkg: string) => path.resolve(__dirname, "node_modules", pkg);

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "src"),
      react: nm("react"),
      "react-dom": nm("react-dom"),
      "react/jsx-runtime": nm("react/jsx-runtime"),
      "react/jsx-dev-runtime": nm("react/jsx-dev-runtime"),
      "lucide-react": nm("lucide-react"),
      recharts: nm("recharts"),
      vitest: nm("vitest"),
      "@testing-library/react": nm("@testing-library/react"),
      "@testing-library/user-event": nm("@testing-library/user-event"),
      "@testing-library/jest-dom": nm("@testing-library/jest-dom"),
    },
  },
  server: {
    port: 5173,
    host: "0.0.0.0",
    allowedHosts: [".trycloudflare.com"],
    fs: {
      allow: [path.resolve(__dirname, "../..")],
    },
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/testSetup.ts"],
    include: ["../../02_tests/frontend/**/*.test.{ts,tsx}", "src/**/*.test.{ts,tsx}"],
  },
});
