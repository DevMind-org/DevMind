import { useCallback, useEffect, useMemo, useState } from "react";

import { ApiClient } from "./api/client";
import { ApprovalsPage } from "./pages/ApprovalsPage";
import { AuditPage } from "./pages/AuditPage";
import { LoginPage } from "./pages/LoginPage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { ReportPage } from "./pages/ReportPage";
import { RunDetailPage } from "./pages/RunDetailPage";

type Route =
  | { name: "projects" }
  | { name: "run"; id: string }
  | { name: "report"; id: string }
  | { name: "approvals" }
  | { name: "audit"; runId?: string };

const TOKEN_KEY = "access_token";

function routeFromHash(): Route {
  const hash = window.location.hash.replace(/^#\/?/, "");
  const [head, tail] = hash.split("/");
  if (head === "runs" && tail) {
    return tail === "report" ? { name: "projects" } : { name: "run", id: tail };
  }
  if (head === "report" && tail) return { name: "report", id: tail };
  if (head === "approvals") return { name: "approvals" };
  if (head === "audit") {
    const query = hash.split("?")[1] ?? "";
    const runId = new URLSearchParams(query).get("run_id") ?? undefined;
    return { name: "audit", runId };
  }
  return { name: "projects" };
}

function hashFor(route: Route): string {
  switch (route.name) {
    case "projects":
      return "#/projects";
    case "run":
      return `#/runs/${route.id}`;
    case "report":
      return `#/report/${route.id}`;
    case "approvals":
      return "#/approvals";
    case "audit":
      return route.runId ? `#/audit?run_id=${route.runId}` : "#/audit";
  }
}

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY));
  const [route, setRoute] = useState<Route>(() => routeFromHash());

  useEffect(() => {
    const onHashChange = () => setRoute(routeFromHash());
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  const navigate = useCallback((next: Route) => {
    window.location.hash = hashFor(next);
    setRoute(next);
  }, []);

  const client = useMemo(() => new ApiClient(token), [token]);

  function handleLoggedIn(newToken: string) {
    localStorage.setItem(TOKEN_KEY, newToken);
    setToken(newToken);
  }

  function logout() {
    localStorage.removeItem(TOKEN_KEY);
    setToken(null);
  }

  if (!token) {
    return <LoginPage onLoggedIn={handleLoggedIn} />;
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <span className="brand">Efficient SLM Assistant</span>
        <nav>
          <button type="button" onClick={() => navigate({ name: "projects" })}>
            Projects
          </button>
          <button type="button" onClick={() => navigate({ name: "approvals" })}>
            Approvals
          </button>
          <button type="button" onClick={() => navigate({ name: "audit" })}>
            Audit log
          </button>
          <button type="button" onClick={logout}>
            Log out
          </button>
        </nav>
      </header>

      {route.name === "projects" && (
        <ProjectsPage
          client={client}
          onOpenRun={(id) => navigate({ name: "run", id })}
          onOpenReport={(id) => navigate({ name: "report", id })}
        />
      )}
      {route.name === "run" && (
        <RunDetailPage
          client={client}
          runId={route.id}
          onOpenReport={(id) => navigate({ name: "report", id })}
          onOpenAudit={(id) => navigate({ name: "audit", runId: id })}
        />
      )}
      {route.name === "report" && (
        <ReportPage
          client={client}
          runId={route.id}
          onOpenRun={(id) => navigate({ name: "run", id })}
        />
      )}
      {route.name === "approvals" && (
        <ApprovalsPage
          client={client}
          onOpenRun={(id) => navigate({ name: "run", id })}
        />
      )}
      {route.name === "audit" && <AuditPage client={client} initialRunId={route.runId} />}
    </div>
  );
}
