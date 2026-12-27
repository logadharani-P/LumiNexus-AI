import { NavLink, Outlet } from "react-router-dom";
import {
  Bell,
  Building2,
  ClipboardList,
  Database,
  LayoutDashboard,
LogOut,
  PieChart,
  Settings as SettingsIcon,
  Sparkles,
  Users,
  Wrench,
  Zap,
} from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { Button } from "./ui";

interface NavItem {
  to: string;
  label: string;
  icon: typeof LayoutDashboard;
}

const citizenItems: NavItem[] = [
  { to: "/citizen", label: "Dashboard", icon: LayoutDashboard },
  { to: "/citizen/report", label: "Report a fault", icon: Zap },
  { to: "/citizen/complaints", label: "My complaints", icon: ClipboardList },
  { to: "/settings", label: "Settings", icon: SettingsIcon },
];

const employeeItems: NavItem[] = [
  { to: "/employee/tasks", label: "My tasks", icon: Wrench },
  { to: "/employee/leave", label: "Leave requests", icon: ClipboardList },
  { to: "/settings", label: "Settings", icon: SettingsIcon },
];

const municipalItems: NavItem[] = [
  { to: "/municipal", label: "Dashboard", icon: LayoutDashboard },
  { to: "/municipal/complaints", label: "Complaints", icon: ClipboardList },
  { to: "/municipal/tasks", label: "Tasks", icon: Wrench },
  { to: "/municipal/employees", label: "Employees", icon: Users },
  { to: "/municipal/leave", label: "Leave", icon: Building2 },
  { to: "/municipal/audit", label: "Audit log", icon: PieChart },
  { to: "/settings", label: "Settings", icon: SettingsIcon },
];

const adminItems: NavItem[] = [{ to: "/municipal/data-import", label: "Data import", icon: Database }];

const maps: Record<string, NavItem[]> = {
  citizen: citizenItems,
  employee: employeeItems,
  municipal: municipalItems,
};

export function Layout() {
  const { user, logout } = useAuth();
  const baseItems = user ? maps[user.role] : [];
  const items = user && user.role === "municipal" && user.is_admin ? [...baseItems, ...adminItems] : baseItems;

  return (
    <div className="min-h-screen bg-[#241a14] text-ivory">
      <div className="lg:flex">
        <aside className="flex lg:w-64 lg:flex-col border-b border-coffee-200/10 bg-coffee-950/95 lg:border-b-0 lg:border-r">
          <div className="flex items-center gap-3 px-5 py-4">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-coffee-700 text-ivory shadow-gold">
              <Zap className="h-5 w-5" />
            </div>
            <div>
              <p className="font-display text-lg font-semibold leading-tight text-ivory">Luminexus AI</p>
              <p className="text-xs text-ivory/45">Smarter streets. Brighter cities.</p>
            </div>
          </div>

          <nav className="flex gap-1 overflow-x-auto px-3 pb-3 lg:flex-col lg:overflow-visible">
            {items.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/citizen" || item.to === "/employee/tasks" || item.to === "/municipal"}
                className={({ isActive }) =>
                  `flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition ${
                    isActive
                      ? "border border-gold-300/25 bg-gold-400/15 text-ivory"
                      : "text-ivory/55 hover:bg-white/5 hover:text-ivory"
                  }`
                }
              >
                <item.icon className="h-4 w-4" />
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="mt-auto hidden border-t border-coffee-200/10 p-4 lg:block">
            <button
              type="button"
              onClick={() => window.dispatchEvent(new Event("luminexus:open-assistant"))}
              className="mb-3 flex w-full items-center gap-2 rounded-xl border border-gold-300/20 bg-gold-400/10 px-3 py-2 text-left text-sm font-medium text-ivory transition hover:bg-gold-400/20"
            >
              <Sparkles className="h-4 w-4 text-gold-300" />
              AI Assistant
            </button>
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-full bg-coffee-700 text-sm font-semibold text-ivory">
                {user?.full_name.slice(0, 1).toUpperCase()}
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-ivory">{user?.full_name}</p>
                <p className="truncate text-xs text-ivory/45">{user?.email}</p>
              </div>
            </div>
            <Button variant="ghost" size="sm" className="mt-3 w-full justify-start text-ivory/70" onClick={logout}>
              <LogOut className="h-4 w-4" /> Sign out
            </Button>
          </div>
        </aside>

        <div className="min-w-0 flex-1">
          <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b border-coffee-200/10 bg-[#241a14]/90 px-5 py-3 backdrop-blur lg:hidden">
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-coffee-700 text-ivory">
                <Zap className="h-4 w-4" />
              </div>
              <span className="font-display font-semibold text-ivory">Luminexus AI</span>
            </div>
            <div className="flex items-center gap-1">
              <Button variant="ghost" size="sm" onClick={() => window.dispatchEvent(new Event("luminexus:open-assistant"))} aria-label="Open AI assistant">
                <Sparkles className="h-4 w-4" />
              </Button>
              <Button variant="ghost" size="sm" onClick={logout} aria-label="Sign out">
                <LogOut className="h-4 w-4" />
              </Button>
            </div>
          </header>

          <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
            {user?.is_demo ? (
              <div className="mb-4 flex items-start gap-2 rounded-xl border border-gold-300/25 bg-gold-400/10 px-4 py-2.5 text-sm text-gold-100">
                <Bell className="mt-0.5 h-4 w-4 shrink-0" />
                <span>
                  Demo session. Seeded sample data is active and labelled for demonstration only; it is not an
                  official municipal record.
                </span>
              </div>
            ) : null}
            <Outlet />
          </main>
        </div>
      </div>
    </div>
  );
}
