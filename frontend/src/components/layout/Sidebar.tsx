import { NavLink } from "react-router-dom";
import {
  BarChart3,
  Brain,
  GitPullRequest,
  Inbox,
  LayoutDashboard,
  MessageSquareCode,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutDashboard },
  { to: "/inbox", label: "Feedback Inbox", icon: Inbox },
  { to: "/analytics", label: "Aspect Analytics", icon: BarChart3 },
  { to: "/memory", label: "Memory Explorer", icon: Brain },
  { to: "/decisions", label: "Decisions & Outcomes", icon: GitPullRequest },
  { to: "/assistant", label: "AI Assistant & Compare", icon: MessageSquareCode },
];

interface SidebarProps {
  open: boolean;
  onClose: () => void;
}

export function Sidebar({ open, onClose }: SidebarProps) {
  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/40 lg:hidden"
          onClick={onClose}
        />
      )}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r bg-card transition-transform duration-200 lg:static lg:translate-x-0",
          open ? "translate-x-0" : "-translate-x-full"
        )}
      >
        <div className="flex h-16 items-center justify-between border-b px-4">
          <NavLink to="/" onClick={onClose} className="flex items-center gap-2 min-w-0">
            <img
              src="/logo-full.png"
              alt="ProductPulse AI"
              className="h-11 w-auto object-contain"
            />
          </NavLink>
          <button
            onClick={onClose}
            className="rounded-md p-1 text-muted-foreground hover:bg-accent lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              onClick={onClose}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-accent hover:text-foreground"
                )
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="border-t p-4 text-xs text-muted-foreground">
          <p className="font-medium text-foreground">Hindsight Cloud Active</p>
          <p className="mt-0.5">Retain · Recall · Reflect</p>
        </div>
      </aside>
    </>
  );
}
