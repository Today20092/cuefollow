import { resolve } from "node:path"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"
import { viteSingleFile } from "vite-plugin-singlefile"

export default defineConfig({
  plugins: [react(), tailwindcss(), viteSingleFile()],
  build: {
    outDir: "../src/cuefollow",
    emptyOutDir: false,
    rolldownOptions: { input: "page.html" },
  },
  resolve: { alias: { "@": resolve(import.meta.dirname, "./src") } },
})
