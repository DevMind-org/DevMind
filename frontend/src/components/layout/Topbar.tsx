import { useState, useRef, useEffect } from 'react';
import { useNavigate, useParams, useLocation } from 'react-router';
import { mockNotifications } from '../../data/mock/notifications';
import { findProject, useProjects } from '../../api/hooks';
import { clearStoredToken } from '../../api/client';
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
  const { projectId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const [notifOpen, setNotifOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const notifRef = useRef<HTMLDivElement>(null);
  const userRef = useRef<HTMLDivElement>(null);

  const { projects } = useProjects();
  const unread = mockNotifications.filter(n => !n.read).length;
  const crumbs = getBreadcrumbs(location.pathname, projectId, projects);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (notifRef.current && !notifRef.current.contains(e.target as Node)) setNotifOpen(false);
      if (userRef.current && !userRef.current.contains(e.target as Node)) setUserMenuOpen(false);
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const typeColor = (type: string) => {
    const map: Record<string, string> = {
      analysis: 'bg-blue-primary/10 text-blue-primary',
      security: 'bg-red-50 text-red-600',
      test: 'bg-green-50 text-green-700',
      pr: 'bg-purple-50 text-purple-700',
      ci: 'bg-cyan-accent/10 text-cyan-hover',
      deployment: 'bg-emerald-50 text-emerald-700',
      agent: 'bg-amber-50 text-amber-700',
    };
    return map[type] || 'bg-slate-100 text-slate-600';
  };

  return (
    <header className="h-12 border-b border-slate-200 bg-white flex items-center px-4 gap-4 flex-shrink-0">
      {/* Breadcrumbs */}
      <nav className="flex items-center gap-1 text-sm flex-1 min-w-0">
        {crumbs.map((crumb, i) => (
          <span key={crumb.path} className="flex items-center gap-1 min-w-0">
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
            onClick={() => setNotifOpen(!notifOpen)}
            className="relative p-1.5 text-slate-500 hover:text-slate-700 hover:bg-slate-100 rounded-md transition-colors"
          >
            <Icon d={icons.bell} size={16} />
            {unread > 0 && (
              <span className="absolute -top-0.5 -right-0.5 w-4 h-4 bg-red-500 text-white text-xs flex items-center justify-center rounded-full font-medium">
                {unread}
              </span>
            )}
          </button>

          {notifOpen && (
            <div className="absolute right-0 top-10 w-80 bg-white border border-slate-200 rounded-lg shadow-lg z-50 overflow-hidden">
              <div className="flex items-center justify-between px-4 py-3 border-b border-slate-100">
                <span className="text-sm font-semibold text-slate-800">Notifications</span>
                <button onClick={() => setNotifOpen(false)} className="text-slate-400 hover:text-slate-600">
                  <Icon d={icons.x} size={14} />
                </button>
              </div>
              <div className="max-h-80 overflow-y-auto">
                {mockNotifications.map(n => (
                  <div key={n.id} className={`px-4 py-3 border-b border-slate-50 hover:bg-slate-50 transition-colors ${!n.read ? 'bg-blue-50/40' : ''}`}>
                    <div className="flex items-start gap-2">
                      <span className={`mt-0.5 px-1.5 py-0.5 rounded text-xs font-medium flex-shrink-0 ${typeColor(n.type)}`}>
                        {n.type}
                      </span>
                      <div className="min-w-0">
                        <div className="text-sm font-medium text-slate-800 leading-tight">{n.title}</div>
                        <div className="text-xs text-slate-500 mt-0.5 leading-relaxed">{n.message}</div>
                        <div className="text-xs text-slate-400 mt-1">{n.timestamp}</div>
                      </div>
                    </div>
                  </div>
                ))}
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
            <div className="w-6 h-6 rounded-full bg-navy flex items-center justify-center text-white text-xs font-bold">M</div>
            <span className="text-sm text-slate-700 font-medium hidden sm:inline">Iliass Dev</span>
          </button>
          {userMenuOpen && (
            <div className="absolute right-0 top-10 w-44 bg-white border border-slate-200 rounded-lg shadow-lg z-50 overflow-hidden">
              <div className="px-4 py-2 border-b border-slate-100">
                <div className="text-sm font-medium text-slate-800">Iliass Developer</div>
                <div className="text-xs text-slate-500">m@acme.dev</div>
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
