import {
  BookOpenText,
  Boxes,
  ChartLine,
  Database,
  FileDown,
  FlaskConical,
  Gauge,
  Play,
  SlidersHorizontal,
  type LucideIcon,
} from "lucide-react"

export interface NavItem {
  href: string
  label: string
  icon: LucideIcon
  group: "study" | "studio" | "help"
}

/** The 9 pages of proposal §17.2, grouped by what the visitor is doing. */
export const NAV: NavItem[] = [
  { href: "/", label: "Overview", icon: Gauge, group: "study" },
  { href: "/findings", label: "Research findings", icon: ChartLine, group: "study" },
  { href: "/data", label: "Datasets", icon: Database, group: "studio" },
  { href: "/lab", label: "Degradation lab", icon: SlidersHorizontal, group: "studio" },
  { href: "/models", label: "Models & explainers", icon: Boxes, group: "studio" },
  { href: "/run", label: "Run experiment", icon: Play, group: "studio" },
  { href: "/runs", label: "Stability dashboard", icon: FlaskConical, group: "studio" },
  { href: "/export", label: "Report export", icon: FileDown, group: "studio" },
  { href: "/methods", label: "Methods & glossary", icon: BookOpenText, group: "help" },
]

export const GROUP_LABEL: Record<NavItem["group"], string> = {
  study: "The study",
  studio: "Test your data",
  help: "Reference",
}
