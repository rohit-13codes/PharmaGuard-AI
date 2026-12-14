import { useEffect, useState } from "react";
import { LoadingCard } from "./components/StatusStates";
import { AuthProvider, useAuth } from "./hooks/useAuth";
import { AppShell, NAV_ITEMS, type PageRoute } from "./layouts/AppShell";
import { AdminPage } from "./pages/AdminPage";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { BiomedicalNlpPage } from "./pages/BiomedicalNlpPage";
import { ClinicalResearchPage } from "./pages/ClinicalResearchPage";
import { DatasetManagerPage } from "./pages/DatasetManagerPage";
import { DrugExplorerPage } from "./pages/DrugExplorerPage";
import { DrugInteractionsPage } from "./pages/DrugInteractionsPage";
import { KnowledgeGraphPage } from "./pages/KnowledgeGraphPage";
import { LoginPage } from "./pages/LoginPage";
import { OverviewPage } from "./pages/OverviewPage";
import { RagAssistantPage } from "./pages/RagAssistantPage";
import { SafetyIntelligencePage } from "./pages/SafetyIntelligencePage";
import { SignalDetectionPage } from "./pages/SignalDetectionPage";

const VALID_ROUTES = new Set<PageRoute>(NAV_ITEMS.map((item) => item.route));

function readHashRoute(): PageRoute {
  if (typeof window === "undefined") return "overview";
  const raw = window.location.hash.replace(/^#\/?/, "").trim() as PageRoute;
  return VALID_ROUTES.has(raw) ? raw : "overview";
}

function AuthenticatedWorkspace() {
  const { user, initializing, hasAnyRole } = useAuth();
  const [route, setRoute] = useState<PageRoute>(readHashRoute);

  useEffect(() => {
    const onHashChange = () => setRoute(readHashRoute());
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  const navigate = (next: PageRoute) => {
    setRoute(next);
    window.location.hash = `#/${next}`;
  };

  if (initializing) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 p-6">
        <LoadingCard label="Restoring session..." />
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  const effectiveRoute: PageRoute =
    route === "admin" && !hasAnyRole("admin") ? "overview" : route;

  return (
    <AppShell activeRoute={effectiveRoute} onNavigate={navigate}>
      {effectiveRoute === "overview" && (
        <OverviewPage onNavigate={navigate} />
      )}
      {effectiveRoute === "drugs" && (
        <DrugExplorerPage onNavigate={navigate} />
      )}
      {effectiveRoute === "safety" && <SafetyIntelligencePage />}
      {effectiveRoute === "signals" && <SignalDetectionPage />}
      {effectiveRoute === "research" && <ClinicalResearchPage />}
      {effectiveRoute === "interactions" && <DrugInteractionsPage />}
      {effectiveRoute === "nlp" && <BiomedicalNlpPage />}
      {effectiveRoute === "assistant" && <RagAssistantPage />}
      {effectiveRoute === "graph" && <KnowledgeGraphPage />}
      {effectiveRoute === "analytics" && <AnalyticsPage />}
      {effectiveRoute === "datasets" && <DatasetManagerPage />}
      {effectiveRoute === "admin" && <AdminPage />}
    </AppShell>
  );
}

export function App() {
  return (
    <AuthProvider>
      <AuthenticatedWorkspace />
    </AuthProvider>
  );
}

export default App;
