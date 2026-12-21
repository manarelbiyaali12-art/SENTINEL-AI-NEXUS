import { Activity, Atom, Database, FlaskConical, GitBranch, History, Info, Lightbulb, Radar, ScanSearch, ShieldAlert, ShieldCheck, SlidersHorizontal, Trophy, LayoutDashboard, Microscope } from "lucide-react";

/** `perm` : permission serveur requise pour voir l'entrée (le serveur reste l'autorité). */
export const NAV = [
  { to: "/executive", key: "executive", icon: LayoutDashboard, perm: "data:read" },
  { to: "/command", key: "command", icon: Radar, perm: "data:read" },
  { to: "/studio", key: "studio", icon: ScanSearch, perm: "predict" },
  { to: "/investigation", key: "investigation", icon: ShieldAlert, perm: "alerts:read" },
  { to: "/replay", key: "replay", icon: History, perm: "data:read" },
  { to: "/forest", key: "forest", icon: GitBranch, perm: "data:read" },
  { to: "/explain", key: "explain", icon: Lightbulb, perm: "data:read" },
  { to: "/arena", key: "arena", icon: Trophy, perm: "model:read" },
  { to: "/threshold", key: "threshold", icon: SlidersHorizontal, perm: "model:read" },
  { to: "/observatory", key: "observatory", icon: Activity, perm: "monitoring:read" },
  { to: "/data", key: "data", icon: Database, perm: "data:read" },
  { to: "/science", key: "science", icon: Microscope, perm: "model:read" },
  { to: "/neural", key: "neural", icon: Atom, perm: "model:read" },
  { to: "/scenarios", key: "scenarios", icon: FlaskConical, perm: "data:read" },
  { to: "/governance", key: "governance", icon: ShieldCheck, perm: "security:read" },
  { to: "/about", key: "about", icon: Info, perm: "data:read" },
] as const;
