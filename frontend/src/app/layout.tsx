import type { Metadata, Viewport } from "next"
import { IBM_Plex_Mono, IBM_Plex_Sans, Space_Grotesk } from "next/font/google"

import { AppShell } from "@/components/shell/app-shell"
import { TooltipProvider } from "@/components/ui/tooltip"

import "./globals.css"

const display = Space_Grotesk({ subsets: ["latin"], weight: ["500", "600", "700"], variable: "--ff-space-grotesk", display: "swap" })
const body = IBM_Plex_Sans({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--ff-plex-sans", display: "swap" })
const readout = IBM_Plex_Mono({ subsets: ["latin"], weight: ["400", "500"], variable: "--ff-plex-mono", display: "swap" })

export const metadata: Metadata = {
  title: { default: "XAI Stability Studio", template: "%s · XAI Stability Studio" },
  description:
    "Do model explanations stay stable when training data degrade? Built-in explanations vs SHAP and LIME under missing values and noise — results and a tool to test your own data.",
}

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f8f9fb" },
    { media: "(prefers-color-scheme: dark)", color: "#121620" },
  ],
}

/** Sets data-theme before first paint (stored choice, else the OS setting) so there is no flash. */
const THEME_SCRIPT = `try{var t=localStorage.getItem("xss-theme");if(t!=="light"&&t!=="dark"){t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"}document.documentElement.dataset.theme=t}catch(e){}`

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning className={`${display.variable} ${body.variable} ${readout.variable}`}>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="antialiased">
        <TooltipProvider>
          <AppShell>{children}</AppShell>
        </TooltipProvider>
      </body>
    </html>
  )
}
