import {ReportSections} from "../../components/ResultView";
import { useEffect, useState } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router';
import { findProject, useLastReport, useProjects } from '../../api/hooks';
import { api, ApiError } from '../../api/client';
import { record } from '../../api/types';
import { Button } from '../../components/common';
import DemoBadge from '../../components/DemoBadge';

function downloadMarkdown(filename: string, text: string) {
  const blob = new Blob([text], { type: 'text/markdown' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

// Minimal, safe Markdown rendering: headings, bold, inline code, lists,
// blockquotes, fenced code, links. Raw HTML in the report is escaped
// implicitly by treating the text as plain text nodes (no dangerouslySetInnerHTML).
function renderInline(text: string, keyPrefix: string) {
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g).filter(Boolean);
  return parts.map((part, i) => {
    if (part.startsWith('`') && part.endsWith('`')) {
      return <code key={`${keyPrefix}-${i}`} className="px-1 py-0.5 rounded bg-slate-100 text-[0.85em] font-mono">{part.slice(1, -1)}</code>;
    }
    if (part.startsWith('**') && part.endsWith('**')) {
      return <strong key={`${keyPrefix}-${i}`}>{part.slice(2, -2)}</strong>;
    }
    return <span key={`${keyPrefix}-${i}`}>{part}</span>;
  });
}

function MarkdownView({ markdown }: { markdown: string }) {
  const lines = markdown.split('\n');
  const blocks: React.ReactNode[] = [];
  let i = 0;
  let listKey = 0;

  const flushList = (items: string[]) => {
    if (!items.length) return;
    const key = `list-${listKey++}`;
    blocks.push(
      <ul key={key} className="list-disc pl-5 space-y-1 my-2">
        {items.map((item, idx) => (
          <li key={idx} className="text-sm text-slate-700 leading-relaxed">{renderInline(item, `${key}-${idx}`)}</li>
        ))}
      </ul>,
    );
  };

  let pendingList: string[] = [];
  while (i < lines.length) {
    const line = lines[i];
    if (line.startsWith('```')) {
      flushList(pendingList);
      pendingList = [];
      const lang = line.slice(3).trim();
      const body: string[] = [];
      i += 1;
      while (i < lines.length && !lines[i].startsWith('```')) {
        body.push(lines[i]);
        i += 1;
      }
      i += 1;
      blocks.push(
        <pre key={`code-${i}`} className="bg-slate-900 text-slate-100 rounded-lg p-3 text-xs overflow-x-auto my-3">
          {body.join('\n')}
        </pre>,
      );
      void lang;
      continue;
    }
    if (line.startsWith('- ')) {
      pendingList.push(line.slice(2));
      i += 1;
      continue;
    }
    flushList(pendingList);
    pendingList = [];
    if (line.startsWith('### ')) {
      blocks.push(<h3 key={i} className="text-base font-semibold text-slate-800 mt-5 mb-2">{renderInline(line.slice(4), `h3-${i}`)}</h3>);
    } else if (line.startsWith('## ')) {
      blocks.push(<h2 key={i} className="text-lg font-bold text-slate-900 mt-7 mb-2 border-b border-slate-200 pb-1">{renderInline(line.slice(3), `h2-${i}`)}</h2>);
    } else if (line.startsWith('# ')) {
      blocks.push(<h1 key={i} className="text-2xl font-bold text-slate-900 mb-3">{renderInline(line.slice(2), `h1-${i}`)}</h1>);
    } else if (line.startsWith('> ')) {
      blocks.push(
        <blockquote key={i} className="border-l-4 border-blue-300 bg-blue-50 px-3 py-2 my-3 text-sm text-slate-600">
          {renderInline(line.slice(2), `bq-${i}`)}
        </blockquote>,
      );
    } else if (line.trim() === '') {
      // spacer
    } else if (/^---+$/.test(line.trim())) {
      blocks.push(<hr key={i} className="my-6 border-slate-200" />);
    } else {
      blocks.push(<p key={i} className="text-sm text-slate-700 leading-relaxed my-2">{renderInline(line, `p-${i}`)}</p>);
    }
    i += 1;
  }
  flushList(pendingList);
  return <div>{blocks}</div>;
}

// Key this component by the exact row ID. A new selection cannot inherit
// the previous report or its download button while the new request loads.
function RunMarkdown({ runId, report }: { runId: string; report: Record<string, unknown> }) {
  const [markdown, setMarkdown] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api().getReportMarkdown(runId)
      .then(text => {
        if (!cancelled) setMarkdown(text);
      })
      .catch(err => {
        if (!cancelled) setError(err instanceof ApiError ? err.message : 'Could not load the Markdown report.');
      });
    return () => { cancelled = true; };
  }, [runId]);

  if (error) return <p role="alert" className="text-sm text-red-600">{error}</p>;
  if (markdown === null) return <p role="status" className="text-sm text-slate-500">Loading Markdown…</p>;
  if (!markdown.trim()) return <p className="text-sm text-slate-500">The report has no Markdown content.</p>;

  return (
    <>
      <div className="flex justify-end mb-3">
        <Button variant="primary" onClick={() => downloadMarkdown(`report-${runId}.md`, markdown)}>
          Download .md
        </Button>
      </div>
      {report.engine === 'adapter' ? <ReportSections report={report}/> : <MarkdownView markdown={markdown} />}
    </>
  );
}

export default function Repository() {
  const { projectId } = useParams();
  const [query] = useSearchParams();
  const navigate = useNavigate();
  const { projects, loading: projectLoading, error: projectError } = useProjects();
  const project = findProject(projects, projectId);
  const { report, runId, loading, error } = useLastReport(projectId);
  const root = `/projects/${projectId}`;
  const selected = query.has('run');
  const agent = record(report?.invocation).agent;

  if (projectLoading) return <p role="status" className="p-6 text-slate-500">Loading project…</p>;
  if (!project) {
    return (
      <div className="p-6 space-y-4">
        <p role="alert" className="text-sm text-slate-600">{projectError || 'Project not found.'}</p>
        <Button onClick={() => navigate('/projects')}>Back to Projects</Button>
      </div>
    );
  }

  return (
    <div className="p-6 max-w-[1200px] mx-auto">
      <div className="flex items-start justify-between gap-4 mb-6 flex-wrap">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Repository</h1>
          <p className="text-sm text-slate-500 mt-1 break-all">
            {project.name} · {project.repo}
            {runId && ` · ${selected ? 'Selected' : 'Latest completed'} run #${runId.slice(0, 8)}`}
          </p>
          {report?.source === 'fixture' && (
            <div className="mt-2 text-sm text-slate-600">Sample project files <DemoBadge isReal={false} /></div>
          )}
        </div>
        {selected && <Button onClick={() => navigate(`${root}/repository`)}>Latest report</Button>}
      </div>

      <div className="bg-white border border-slate-200 rounded-lg p-6">
        {loading ? (
          <p role="status" className="text-sm text-slate-500">Loading report…</p>
        ) : error ? (
          <p role="alert" className="text-sm text-red-600">{error}</p>
        ) : !report || !runId ? (
          <div className="text-center py-6">
            <h2 className="text-base font-semibold text-slate-800 mb-2">
              {selected ? 'Report unavailable for this project' : 'No completed report yet'}
            </h2>
            <p className="text-sm text-slate-500 mb-4">
              {selected ? 'Select a completed run from this project.' : 'Choose an agent and a prompt to generate a report.'}
            </p>
            <Button variant="primary" onClick={() => navigate(`${root}/agents`)}>Go to AI Agents</Button>
          </div>
        ) : (
          <>
            <RunMarkdown report={report} key={`${projectId}/${runId}`} runId={runId} />
            <div className="flex gap-2 mt-8 pt-4 border-t border-slate-100 flex-wrap">
              <Button onClick={() => navigate(`${root}/agents/${runId}`)}>Open agent run</Button>
              {(!agent || agent === 'code_analysis') && Object.keys(record(report.analysis)).length > 0 && (
                <Button onClick={() => navigate(`${root}/analysis?run=${runId}`)}>Code Analysis</Button>
              )}
              {(!agent || agent === 'test_generation') && Object.keys(record(report.tests)).length > 0 && (
                <Button onClick={() => navigate(`${root}/tests/${runId}`)}>Tests</Button>
              )}
              {(!agent || agent === 'review') && Object.keys(record(report.review)).length > 0 && (
                <Button onClick={() => navigate(`${root}/review?run=${runId}`)}>Code Review</Button>
              )}
              <Button onClick={() => navigate(`${root}/agents`)}>AI Agents</Button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
