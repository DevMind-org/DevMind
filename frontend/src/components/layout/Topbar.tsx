import { useCurrentUser } from '../../api/currentUser';
import { useState, useRef, useEffect } from 'react';
import { useNavigate, useParams, useLocation } from 'react-router';
// (mock notifications removed in audit wave 2: no notification backend yet)
import { findProject, useProjects } from '../../api/hooks';
import { api, clearStoredToken, type AnalysisRun } from '../../api/client';
import type { Project } from '../../types';

const Icon = ({ d, size = 16 }: { d: string; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
);

const icons = {
  search: 'M21 21l-6-6m2-5a7 7 0 1 1-14 0 7 7 0 0 1 14 0z',
  bell: 'M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9M13.73 21a2 2 0 0 1-3.46 0',
  chevronRight: 'M9 18l6-6-6-6',
  user: 'M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z',
  logout: 'M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9',
  settings: 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z',
  x: 'M18 6L6 18M6 6l12 12',
};

function getBreadcrumbs(pathname: string, projectId?: string, projects: Project[] = []) {
  const project = projectId ? findProject(projects, projectId) : null;
  const crumbs = [{ label: 'DevMind', path: '/dashboard' }];

  if (pathname.startsWith('/projects')) {
    crumbs.push({ label: 'Projects', path: '/projects' });
    if (project) {
      crumbs.push({ label: project.name, path: `/projects/${projectId}` });
      const sub = pathname.replace(`/projects/${projectId}`, '').replace(/^\//, '');
      const subMap: Record<string, string> = {
        repository: 'Repository',
        analysis: 'Code Analysis',
        security: 'Security',
        tests: 'Tests',
        agents: 'AI Agents',
        issues: 'Issues',
        review: 'Code Review',
        pulls: 'Pull Requests',
        cicd: 'CI/CD',
        infrastructure: 'Infrastructure',
      };
      const subLabel = subMap[sub.split('/')[0]];
      if (subLabel) crumbs.push({ label: subLabel, path: pathname });
    } else if (pathname === '/projects/connect') {
      crumbs.push({ label: 'Connect Repository', path: '/projects/connect' });
    }
  } else if (pathname.startsWith('/models')) {
    crumbs.push({ label: 'Models', path: '/models' });
  } else if (pathname === '/verification') {
    crumbs.push({ label: 'Verification', path: '/verification' });
  } else if (pathname === '/evaluation') {
    crumbs.push({ label: 'Evaluation', path: '/evaluation' });
  } else if (pathname === '/llmops') {
    crumbs.push({ label: 'LLMOps', path: '/llmops' });
  } else if (pathname === '/settings') {
    crumbs.push({ label: 'Settings', path: '/settings' });
  } else if (pathname === '/dashboard') {
    crumbs.push({ label: 'Dashboard', path: '/dashboard' });
  }

  return crumbs;
}

interface TopbarProps {
  onSearchOpen: () => void;
}

export default function Topbar({ onSearchOpen }: TopbarProps) {
  const user = useCurrentUser();
  const { projectId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const [notifOpen, setNotifOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const notifRef = useRef<HTMLDivElement>(null);
  const userRef = useRef<HTMLDivElement>(null);

  const { projects } = useProjects();
  const [activity, setActivity] = useState<AnalysisRun[] | null>(null);
  const [activityError, setActivityError] = useState(false);
  useEffect(() => {
    if (!notifOpen) return;
    let active = true;
    setActivity(null);
    setActivityError(false);
    api().listRuns().then(rows => {
      if (active) setActivity(rows.slice(0, 6));
    }).catch(() => { if (active) setActivityError(true); });
    return () => { active = false; };
  }, [notifOpen]);
  const crumbs = getBreadcrumbs(location.pathname, projectId, projects);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (notifRef.current && !notifRef.current.contains(e.target as Node)) setNotifOpen(false);
      if (userRef.current && !userRef.current.contains(e.target as Node)) setUserMenuOpen(false);
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  return (
    <header className="h-12 border-b border-slate-200 bg-white flex items-center px-4 gap-4 flex-shrink-0">
      {/* Breadcrumbs */}
      <nav className="flex items-center gap-1 text-sm flex-1 min-w-0">
        {crumbs.map((crumb, i) => (
          <span key={crumb.label+crumb.path} className="flex items-center gap-1 min-w-0">
            {i > 0 && <Icon d={icons.chevronRight} size={12} />}
            {i === crumbs.length - 1 ? (
              <span className="text-slate-800 font-medium truncate">{crumb.label}</span>
            ) : (
              <button
                onClick={() => navigate(crumb.path)}
                className="text-slate-500 hover:text-blue-primary transition-colors truncate"
              >
                {crumb.label}
              </button>
            )}
          </span>
        ))}
      </nav>

      {/* Right side */}
      <div className="flex items-center gap-2 flex-shrink-0">
        {/* Search */}
        <button
          onClick={onSearchOpen}
          className="flex items-center gap-2 px-3 py-1.5 text-sm text-slate-500 bg-slate-100 hover:bg-slate-200 rounded-md transition-colors"
        >
          <Icon d={icons.search} size={14} />
          <span className="hidden sm:inline">Search</span>
          <kbd className="hidden sm:inline-flex items-center gap-0.5 px-1.5 py-0.5 text-xs bg-white border border-slate-200 rounded text-slate-400">⌘K</kbd>
        </button>

        {/* Notifications */}
        <div className="relative" ref={notifRef}>
          <button
            aria-label="Recent activity" aria-expanded={notifOpen}
            onClick={() => setNotifOpen(!notifOpen)}
            className="relative p-1.5 text-slate-500 hover:text-slate-700 hover:bg-slate-100 rounded-md transition-colors"
          >
            <Icon d={icons.bell} size={16} />
          </button>

          {notifOpen && (
            <div className="absolute right-0 top-10 w-80 bg-white border border-slate-200 rounded-lg shadow-lg z-50 overflow-hidden">
              <div className="flex items-center justify-between px-4 py-3 border-b border-slate-100">
                <span className="text-sm font-semibold text-slate-800">Recent activity</span>
                <button aria-label="Close activity" onClick={() => setNotifOpen(false)} className="text-slate-400 hover:text-slate-600">
                  <Icon d={icons.x} size={14} />
                </button>
              </div>
              <div className="px-4 py-6 text-center text-sm text-slate-400">
                {activityError ? 'Could not load activity.' : !activity ? 'Loading…' : !activity.length ? 'No agent runs yet.' :
                  activity.map(row => <button key={row.id} onClick={() => {
                    setNotifOpen(false);
                    navigate(`/projects/${row.project_id}/agents/${row.id}`);
                  }} className="block w-full py-2 border-b border-slate-100 text-left text-slate-700 hover:text-blue-primary">
                    {row.target_agent?.replace(/_/g, ' ') ?? 'Full run'} · {row.report?.status === "partial" ? "partial" : row.status}
                    <span className="block truncate text-xs text-slate-500">{projects.find(p => p.id === row.project_id)?.name ?? row.project_id} · #{row.id.slice(0,8)}</span>
                  </button>)}
              </div>
            </div>
          )}
        </div>

        {/* User */}
        <div className="relative" ref={userRef}>
          <button
            onClick={() => setUserMenuOpen(!userMenuOpen)}
            className="flex items-center gap-2 px-2 py-1.5 rounded-md hover:bg-slate-100 transition-colors"
          >
            <div className="w-6 h-6 rounded-full bg-navy flex items-center justify-center text-white text-xs font-bold">{user.initials}</div>
            <span className="text-sm text-slate-700 font-medium hidden sm:inline max-w-44 truncate">{user.name}</span>
          </button>
          {userMenuOpen && (
            <div className="absolute right-0 top-10 w-64 break-all bg-white border border-slate-200 rounded-lg shadow-lg z-50 overflow-hidden">
              <div className="px-4 py-2 border-b border-slate-100">
                <div className="text-sm font-medium text-slate-800">{user.name}</div>
                <div className="text-xs text-slate-500">{user.email}</div>
              </div>
              <button
                onClick={() => navigate('/settings')}
                className="w-full flex items-center gap-2 px-4 py-2 text-sm text-slate-600 hover:bg-slate-50 transition-colors"
              >
                <Icon d={icons.settings} size={14} />Settings
              </button>
              <button
                onClick={() => { clearStoredToken(); sessionStorage.removeItem('devmind_auth'); navigate('/login'); }}
                className="w-full flex items-center gap-2 px-4 py-2 text-sm text-red-600 hover:bg-red-50 transition-colors"
              >
                <Icon d={icons.logout} size={14} />Sign out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
