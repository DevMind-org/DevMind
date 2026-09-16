import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router';
import { mockProjects } from '../../data/mock/projects';
import { mockIssues } from '../../data/mock/issues';

interface GlobalSearchProps {
  onClose: () => void;
}

export default function GlobalSearch({ onClose }: GlobalSearchProps) {
  const [query, setQuery] = useState('');
  const inputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();

  useEffect(() => { inputRef.current?.focus(); }, []);

  const allResults = [
    ...mockProjects.map(p => ({ type: 'Project', label: p.name, sub: p.repo, path: `/projects/${p.id}` })),
    ...mockIssues.slice(0, 5).map(i => ({ type: 'Issue', label: i.title, sub: i.file, path: `/projects/${i.projectId}/issues` })),
    { type: 'Page', label: 'Models', sub: 'AI model management', path: '/models' },
    { type: 'Page', label: 'Evaluation', sub: 'Model comparison experiments', path: '/evaluation' },
    { type: 'Page', label: 'LLMOps', sub: 'Token usage and agent monitoring', path: '/llmops' },
    { type: 'Page', label: 'Settings', sub: 'Account and configuration', path: '/settings' },
  ];

  const filtered = query.length > 0
    ? allResults.filter(r => r.label.toLowerCase().includes(query.toLowerCase()) || r.sub.toLowerCase().includes(query.toLowerCase()))
    : allResults.slice(0, 8);

  const typeColors: Record<string, string> = {
    Project: 'bg-blue-primary/10 text-blue-primary',
    Issue: 'bg-red-50 text-red-600',
    Page: 'bg-slate-100 text-slate-600',
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-[15vh]" onClick={onClose}>
      <div
        className="w-full max-w-lg bg-white border border-slate-200 rounded-xl shadow-2xl overflow-hidden"
        onClick={e => e.stopPropagation()}
      >
        <div className="flex items-center gap-3 px-4 py-3 border-b border-slate-100">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#64748b" strokeWidth="1.75">
            <path d="M21 21l-6-6m2-5a7 7 0 1 1-14 0 7 7 0 0 1 14 0z" />
          </svg>
          <input
            ref={inputRef}
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder="Search projects, files, issues, agents..."
            className="flex-1 text-sm text-slate-800 placeholder-slate-400 outline-none bg-transparent"
            onKeyDown={e => e.key === 'Escape' && onClose()}
          />
          <kbd className="text-xs px-1.5 py-0.5 bg-slate-100 border border-slate-200 rounded text-slate-400">ESC</kbd>
        </div>
        <div className="max-h-80 overflow-y-auto py-2">
          {filtered.length === 0 ? (
            <div className="px-4 py-6 text-sm text-slate-400 text-center">No results for "{query}"</div>
          ) : (
            filtered.map((r, i) => (
              <button
                key={i}
                onClick={() => { navigate(r.path); onClose(); }}
                className="w-full flex items-center gap-3 px-4 py-2.5 hover:bg-slate-50 transition-colors text-left"
              >
                <span className={`px-1.5 py-0.5 rounded text-xs font-medium flex-shrink-0 ${typeColors[r.type] || 'bg-slate-100 text-slate-600'}`}>
                  {r.type}
                </span>
                <div className="min-w-0">
                  <div className="text-sm font-medium text-slate-800 truncate">{r.label}</div>
                  <div className="text-xs text-slate-500 truncate">{r.sub}</div>
                </div>
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
