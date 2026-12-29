import { useParams, useNavigate } from 'react-router';
// Audit wave 2 (step 4): no fake file tree/code viewer. Repository browsing
// needs a backend endpoint (get_repository_tree exists in MCP policies but
// is not exposed as HTTP yet) — show an honest state instead of mock Java.
import { findProject, useProjects } from '../../api/hooks';
import { isRealProjectId } from '../../api/adapters';
import { Button } from '../../components/common';

export default function Repository() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const { projects } = useProjects();
  const project = findProject(projects, projectId);
  const isReal = isRealProjectId(projectId);

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <div className="mb-6">
        <h1 className="text-xl font-bold text-slate-900">Repository</h1>
        <p className="text-sm text-slate-500 mt-1">
          {project ? `${project.name} · ${project.repo}` : 'Repository browser'}
        </p>
      </div>

      <div className="bg-white border border-slate-200 rounded-lg p-8 text-center">
        <h2 className="text-base font-semibold text-slate-800 mb-2">
          {isReal ? 'File browser not wired yet' : 'Demo project — no repository files'}
        </h2>
        <p className="text-sm text-slate-500 mb-4 max-w-xl mx-auto">
          {isReal
            ? 'The backend can already fetch the real tree via GitHub MCP (get_repository_tree) during runs, but no HTTP endpoint exposes it here yet. '
            : 'This is a demo/mock project, so there are no real files to browse. '}
          Launch a run from AI Agents to analyze the real sources — findings, tests and review appear in their pages.
        </p>
        <div className="flex gap-2 justify-center flex-wrap">
          <Button variant="primary" onClick={() => navigate(`/projects/${projectId}/agents`)}>
            Go to AI Agents
          </Button>
          <Button variant="secondary" onClick={() => navigate(`/projects/${projectId}/analysis`)}>
            View Analysis
          </Button>
          <Button variant="secondary" onClick={() => navigate(`/projects/${projectId}/tests`)}>
            View Tests
          </Button>
        </div>
      </div>
    </div>
  );
}
