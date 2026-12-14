import type { ReactNode } from "react";
import { Badge } from "../components/StatusStates";
import { useAuth } from "../hooks/useAuth";
import { useTheme } from "../hooks/useTheme";

export type PageRoute =
  | "overview"
  | "drugs"
  | "safety"
  | "signals"
  | "research"
  | "interactions"
  | "nlp"
  | "assistant"
  | "graph"
  | "analytics"
  | "datasets"
  | "admin";

export const NAV_ITEMS: Array<{
  route: PageRoute;
  label: string;
  adminOnly?: boolean;
}> = [
  { route: "overview", label: "Overview" },
  { route: "drugs", label: "Drug Explorer" },
  { route: "safety", label: "Safety Intelligence" },
  { route: "signals", label: "Signal Detection" },
  { route: "research", label: "Clinical Research" },
  { route: "interactions", label: "Drug Interactions" },
  { route: "nlp", label: "Biomedical NLP" },
  { route: "assistant", label: "AI Research Assistant" },
  { route: "graph", label: "Knowledge Graph" },
  { route: "analytics", label: "Analytics" },
  { route: "datasets", label: "Dataset Manager" },
  { route: "admin", label: "Administration", adminOnly: true }
];

export function AppShell({
  activeRoute,
  onNavigate,
  children
}: {
  activeRoute: PageRoute;
  onNavigate: (route: PageRoute) => void;
  children: ReactNode;
}) {
  const { theme, toggleTheme } = useTheme();
  const {
    user,
    hasAnyRole,
    logout,
    selectedMedicineId,
    selectedMedicineName,
    setSelectedMedicine
  } = useAuth();

  const visibleNav = NAV_ITEMS.filter(
    (item) => !item.adminOnly || hasAnyRole("admin")
  );

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100 transition-colors">
      <header className="border-b border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-3.5">
          <div>
            <h1 className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">
              PharmaGuard AI
            </h1>
            <p className="text-xs text-slate-600 dark:text-slate-400">
              Pharmaceutical Safety &amp; Clinical Intelligence Platform
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {selectedMedicineId && (
              <div className="flex items-center gap-2 rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-1 text-xs text-sky-800 dark:border-sky-800 dark:bg-sky-950 dark:text-sky-200">
                <span>Focus: {selectedMedicineName}</span>
                <button
                  type="button"
                  onClick={() => setSelectedMedicine("", "")}
                  className="font-semibold hover:underline cursor-pointer"
                  aria-label="Clear selected medicine"
                >
                  ×
                </button>
              </div>
            )}

            {user && (
              <div className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
                <span className="font-medium">{user.email}</span>
                <Badge tone="sky">{user.roles.join(", ")}</Badge>
              </div>
            )}

            <button
              type="button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
              className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700 cursor-pointer"
            >
              {theme === "light" ? "Dark Theme" : "Light Theme"}
            </button>

            {user && (
              <button
                type="button"
                onClick={() => void logout()}
                className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 cursor-pointer"
              >
                Sign Out
              </button>
            )}
          </div>
        </div>
      </header>

      <div className="mx-auto flex w-full max-w-7xl flex-1 flex-col md:flex-row">
        <nav
          aria-label="Primary navigation"
          className="w-full md:w-60 shrink-0 border-b md:border-b-0 md:border-r border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
        >
          <ul className="flex md:flex-col gap-1 overflow-x-auto">
            {visibleNav.map((item) => {
              const active = item.route === activeRoute;
              return (
                <li key={item.route} className="shrink-0">
                  <button
                    type="button"
                    onClick={() => onNavigate(item.route)}
                    className={`w-full text-left rounded-lg px-3 py-2 text-xs font-medium transition-colors cursor-pointer ${
                      active
                        ? "bg-sky-50 text-sky-700 border border-sky-200 dark:bg-sky-950 dark:text-sky-200 dark:border-sky-800"
                        : "text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                    }`}
                  >
                    {item.label}
                  </button>
                </li>
              );
            })}
          </ul>
        </nav>

        <main className="flex-1 p-6">{children}</main>
      </div>

      <footer className="border-t border-amber-200 bg-amber-50 dark:border-amber-900/60 dark:bg-amber-950/40">
        <div className="mx-auto max-w-7xl px-6 py-3 text-xs text-amber-900 dark:text-amber-200">
          <strong>Research &amp; Analytical Prototype Notice:</strong> Not a
          medical device, diagnostic system, or prescribing tool. Statistical
          associations do not establish causality or clinical incidence.
        </div>
      </footer>
    </div>
  );
}
