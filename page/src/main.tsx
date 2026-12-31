import { StrictMode } from "react"
import { createRoot } from "react-dom/client"

import "./index.css"
import { App } from "./App"
import { Remote } from "./remote"
import { ThemeProvider } from "@/components/theme-provider"

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ThemeProvider>
      {location.pathname === "/phone" ? <Remote /> : <App />}
    </ThemeProvider>
  </StrictMode>
)
