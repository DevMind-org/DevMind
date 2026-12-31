import { createBrowserRouter, Navigate } from 'react-router';
import AppLayout from '../components/layout/AppLayout';
import Login from '../pages/Login';
import Dashboard from '../pages/Dashboard';
import Projects from '../pages/Projects';
import ConnectRepository from '../pages/Projects/Connect';
import ProjectOverview from '../pages/ProjectOverview';
import Repository from '../pages/Repository';
import Analysis from '../pages/Analysis';
import Security from '../pages/Security';
import Tests from '../pages/Tests';
import TestRun from '../pages/Tests/TestRun';
import Agents from '../pages/Agents';
import AgentRun from '../pages/Agents/AgentRun';
import Issues from '../pages/Issues';
import CodeReview from '../pages/Review';
import PullRequests from '../pages/PullRequests';
import CICD from '../pages/CICD';
import Infrastructure from '../pages/Infrastructure';
import Models from '../pages/Models';
import Verification from '../pages/Verification';
import Evaluation from '../pages/Evaluation';
import LLMOps from '../pages/LLMOps';
import Settings from '../pages/Settings';

export const router = createBrowserRouter([
  { path: '/adapter-lab', lazy: async () => ({ Component: (await import('../pages/AdapterLab')).default }) },
  {
    path: '/login',
    Component: Login,
  },
  {
    path: '/',
    Component: AppLayout,
    children: [
      { index: true, element: <Navigate to="/dashboard" replace /> },
      { path: 'dashboard', Component: Dashboard },
      { path: 'projects', Component: Projects },
      { path: 'projects/connect', Component: ConnectRepository },
      { path: 'projects/:projectId', Component: ProjectOverview },
      { path: 'projects/:projectId/repository', Component: Repository },
      { path: 'projects/:projectId/analysis', Component: Analysis },
      { path: 'projects/:projectId/security', Component: Security },
      { path: 'projects/:projectId/tests', Component: Tests },
      { path: 'projects/:projectId/tests/:testRunId', Component: TestRun },
      { path: 'projects/:projectId/agents', Component: Agents },
      { path: 'projects/:projectId/agents/:runId', Component: AgentRun },
      { path: 'projects/:projectId/issues', Component: Issues },
      { path: 'projects/:projectId/review', Component: CodeReview },
      { path: 'projects/:projectId/pulls', Component: PullRequests },
      { path: 'projects/:projectId/cicd', Component: CICD },
      { path: 'projects/:projectId/infrastructure', Component: Infrastructure },
      { path: 'models', Component: Models },
      { path: 'models/:modelId', Component: Models },
      { path: 'verification', Component: Verification },
      { path: 'evaluation', Component: Evaluation },
      { path: 'llmops', Component: LLMOps },
      { path: 'settings', Component: Settings },
    ],
  },
]);
