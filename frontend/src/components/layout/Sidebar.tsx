import { useCurrentUser } from '../../api/currentUser';
import { useState } from 'react';
import { NavLink, useParams, useLocation } from 'react-router';
import { findProject, useProjects } from '../../api/hooks';

interface NavItem {
  label: string;
  path: string;
  icon: React.ReactNode;
}

const Icon = ({ d, size = 16 }: { d: string; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
);

const icons = {
  grid: 'M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z',
  folder: 'M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z',
  home: 'M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z',
  code: 'M16 18l6-6-6-6M8 6l-6 6 6 6',
  shield: 'M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z',
  test: 'M9 11l3 3L22 4M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11',
  cpu: 'M18 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2zm-7 13H7v-4h4v4zm0-6H7V7h4v4zm6 6h-4v-4h4v4zm0-6h-4V7h4v4z',
  alert: 'M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0zM12 9v4M12 17h.01',
  gitPr: 'M18 15l-6-6-6 6M6 9v12M18 9v12',
  gitMerge: 'M18 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 12V3M18 15V3M6 9a9 9 0 0 0 9 9',
  zap: 'M13 2L3 14h9l-1 8 10-12h-9l1-8z',
  server: 'M2 2h20v8H2zM2 14h20v8H2zM6 6h.01M6 18h.01',
  box: 'M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z',
  activity: 'M22 12h-4l-3 9L9 3l-3 9H2',
  settings: 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z',
  user: 'M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z',
  chevronLeft: 'M15 18l-6-6 6-6',
  chevronRight: 'M9 18l6-6-6-6',
  brain: 'M9.5 2A2.5 2.5 0 0 1 12 4.5v15a2.5 2.5 0 0 1-4.96-.46 2.5 2.5 0 0 1-1.49-4.72A2.5 2.5 0 0 1 6.5 9.5a2.5 2.5 0 0 1 3-2.47V2zM14.5 2A2.5 2.5 0 0 0 12 4.5v15a2.5 2.5 0 0 0 4.96-.46 2.5 2.5 0 0 0 1.49-4.72A2.5 2.5 0 0 0 17.5 9.5a2.5 2.5 0 0 0-3-2.47V2z',
  flask: 'M9 3h6M10 3v6l-4 7a2 2 0 0 0 1.73 3h8.54A2 2 0 0 0 18 16l-4-7V3',
  gitBranch: 'M6 3v12M18 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM18 9a9 9 0 0 1-9 9',
  layers: 'M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5',
};

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
}

export default function Sidebar({ collapsed, onToggle }: SidebarProps) {
  const user = useCurrentUser();
  const { projectId } = useParams();
  const location = useLocation();
  const { projects, loading: projectsLoading } = useProjects();
  const currentProject = findProject(projects, projectId) ?? null;
  // Always show project tabs on a project route (even while the list loads
  // or if the project belongs to another account) — never silently hide them.
  const showProjectNav = !!projectId;

  const globalNav: NavItem[] = [
    { label: 'Verification', path: '/verification', icon: <Icon d={icons.activity} /> },
    { label: 'Adapter lab', path: '/adapter-lab', icon: <Icon d={icons.flask} /> },
    { label: 'Overview', path: '/dashboard', icon: <Icon d={icons.grid} /> },
    { label: 'Projects', path: '/projects', icon: <Icon d={icons.folder} /> },
  ];

  const projectNav: NavItem[] = showProjectNav ? [
    { label: 'Overview', path: `/projects/${projectId}`, icon: <Icon d={icons.home} /> },
    { label: 'Repository', path: `/projects/${projectId}/repository`, icon: <Icon d={icons.code} /> },
    { label: 'Code Analysis', path: `/projects/${projectId}/analysis`, icon: <Icon d={icons.activity} /> },
    { label: 'Security', path: `/projects/${projectId}/security`, icon: <Icon d={icons.shield} /> },
    { label: 'Tests', path: `/projects/${projectId}/tests`, icon: <Icon d={icons.test} /> },
    { label: 'AI Agents', path: `/projects/${projectId}/agents`, icon: <Icon d={icons.brain} /> },
    { label: 'Issues', path: `/projects/${projectId}/issues`, icon: <Icon d={icons.alert} /> },
    { label: 'Code Review', path: `/projects/${projectId}/review`, icon: <Icon d={icons.gitBranch} /> },
    { label: 'Pull Requests', path: `/projects/${projectId}/pulls`, icon: <Icon d={icons.gitMerge} /> },
    { label: 'CI/CD', path: `/projects/${projectId}/cicd`, icon: <Icon d={icons.zap} /> },
    { label: 'Infrastructure', path: `/projects/${projectId}/infrastructure`, icon: <Icon d={icons.server} /> },
  ] : [];

  const platformNav: NavItem[] = [
    { label: 'Models', path: '/models', icon: <Icon d={icons.box} /> },
    { label: 'Evaluation', path: '/evaluation', icon: <Icon d={icons.flask} /> },
    { label: 'LLMOps', path: '/llmops', icon: <Icon d={icons.layers} /> },
  ];

  const isActive = (path: string) => {
    if (path === `/projects/${projectId}`) {
      return location.pathname === path;
    }
    return location.pathname === path || location.pathname.startsWith(path + '/');
  };

  const navItemClass = (active: boolean) =>
    `flex items-center gap-3 px-3 py-2 rounded-md text-sm transition-colors duration-150 cursor-pointer select-none ${
      active
        ? 'bg-blue-hov text-white font-medium'
        : 'text-sidebar-text hover:bg-white/10 hover:text-white'
    }`;

  const SectionLabel = ({ label }: { label: string }) =>
    collapsed ? null : (
      <div className="px-3 mb-1 mt-4 text-xs font-semibold uppercase tracking-widest text-sidebar-muted">
        {label}
      </div>
    );
  return (
    <aside
      className={`flex flex-col h-full bg-navy transition-sidebar flex-shrink-0 ${
        collapsed ? 'w-14' : 'w-56'
      }`}
    >
      {/* Logo */}
      <div className="flex items-center justify-between px-4 py-4 border-b border-white/10 flex-shrink-0">
        {!collapsed && (
          <div className="flex items-center gap-2 min-w-0">
            <div className="w-7 h-7 rounded-md bg-cyan-accent flex items-center justify-center flex-shrink-0">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#03045E" strokeWidth="2.5">
                <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" />
              </svg>
            </div>
            <div className="min-w-0">
              <div className="text-white font-bold text-sm leading-tight truncate">DevMind</div>
              <div className="text-sidebar-muted text-xs leading-tight truncate">AI Eng Platform</div>
            </div>
          </div>
        )}
        {collapsed && (
          <div className="w-7 h-7 rounded-md bg-cyan-accent flex items-center justify-center mx-auto">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#03045E" strokeWidth="2.5">
              <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" />
            </svg>
          </div>
        )}
        <button
          onClick={onToggle}
          className="text-sidebar-muted hover:text-white transition-colors ml-auto"
        >
          <Icon d={collapsed ? icons.chevronRight : icons.chevronLeft} size={14} />
        </button>
      </div>

      {/* Nav */}
      <nav className="flex-1 overflow-y-auto sidebar-scroll px-2 py-2">
        <SectionLabel label="Workspace" />
        {globalNav.map(item => (
          <NavLink
            key={item.path}
            to={item.path}
            className={navItemClass(isActive(item.path))}
            title={collapsed ? item.label : undefined}
          >
            <span className="flex-shrink-0">{item.icon}</span>
            {!collapsed && <span className="truncate">{item.label}</span>}
          </NavLink>
        ))}

        {showProjectNav && (
          <>
            <SectionLabel label={collapsed ? '' : currentProject ? (currentProject.name.length > 14 ? currentProject.name.substring(0, 14) + '…' : currentProject.name) : (projectsLoading ? 'Loading…' : 'This project')} />
            {projectsLoading && <div className="px-3 py-1 text-xs text-sidebar-muted">Loading project…</div>}
            {!projectsLoading && !currentProject && (
              <div className="px-3 py-1 text-xs text-sidebar-muted">
                Project not in your list (check you’re signed in with the owner account).
              </div>
            )}
            {projectNav.map(item => (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.path === `/projects/${projectId}`}
                className={() => navItemClass(isActive(item.path))}
                title={collapsed ? item.label : undefined}
              >
                <span className="flex-shrink-0">{item.icon}</span>
                {!collapsed && <span className="truncate">{item.label}</span>}
              </NavLink>
            ))}
          </>
        )}

        <SectionLabel label="Platform" />
        {platformNav.map(item => (
          <NavLink
            key={item.path}
            to={item.path}
            className={navItemClass(isActive(item.path))}
            title={collapsed ? item.label : undefined}
          >
            <span className="flex-shrink-0">{item.icon}</span>
            {!collapsed && <span className="truncate">{item.label}</span>}
          </NavLink>
        ))}
      </nav>

      {/* Bottom */}
      <div className="border-t border-white/10 px-2 py-2 flex-shrink-0">
        <NavLink
          to="/settings"
          className={navItemClass(location.pathname === '/settings')}
          title={collapsed ? 'Settings' : undefined}
        >
          <span className="flex-shrink-0"><Icon d={icons.settings} /></span>
          {!collapsed && <span>Settings</span>}
        </NavLink>
        <div className={`flex items-center gap-2 px-3 py-2 mt-1 ${collapsed ? 'justify-center' : ''}`}>
          <div className="w-6 h-6 rounded-full bg-cyan-accent/30 flex items-center justify-center flex-shrink-0 text-cyan-accent text-xs font-bold">
            {user.initials}
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <div className="text-white text-xs font-medium truncate">{user.name}</div>
              <div className="text-sidebar-muted text-xs truncate">{user.email}</div>
            </div>
          )}
        </div>
      </div>
    </aside>
  );
}
