import argparse
import asyncio
import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, Optional

from .client import get_analysis_data
from .config import SONARQUBE_CONFIG, SonarQubeConfig
from .scanner import ScannerRun, run_scanner, wait_for_analysis
from .sonar_api import SonarQubeAPI


logger = logging.getLogger(__name__)


class SonarQubeAnalysisError(RuntimeError):
	pass


def _validate_project_identity(project_key: str, project_name: str) -> None:
	if not project_key or not project_key.strip():
		raise ValueError("project_key must not be empty")
	if not re.fullmatch(r"[A-Za-z0-9_.:-]+", project_key):
		raise ValueError("project_key may contain only letters, numbers, '.', '_', ':' and '-'")
	if not project_name or not project_name.strip():
		raise ValueError("project_name must not be empty")


async def analyze_project(
	project_path: Path,
	project_key: str,
	project_name: str,
	config: SonarQubeConfig = SONARQUBE_CONFIG,
	api: Optional[SonarQubeAPI] = None,
) -> Dict[str, Any]:
	"""Run a SonarQube scan and collect its results through the official MCP server."""
	project_path = Path(project_path).expanduser().resolve()
	if not project_path.is_dir():
		raise ValueError(f"Project directory does not exist: {project_path}")
	_validate_project_identity(project_key, project_name)
	config.require_bootstrap_token()
	api = api or SonarQubeAPI(config)

	try:
		project_created = await asyncio.to_thread(api.ensure_project, project_key, project_name)
		scanner_token, token_name = await asyncio.to_thread(api.create_analysis_token, project_key)
	except Exception as exc:
		raise SonarQubeAnalysisError(f"Could not prepare SonarQube project: {exc}") from exc

	scanner_run: Optional[ScannerRun] = None
	compute_engine: Optional[Dict[str, Optional[str]]] = None
	workflow_error: Optional[BaseException] = None
	try:
		scanner_run = await asyncio.to_thread(
			run_scanner,
			project_path,
			project_key,
			project_name,
			scanner_token,
			config,
		)
		compute_engine = await asyncio.to_thread(
			wait_for_analysis,
			api,
			scanner_run.task_id,
			config,
		)
	except BaseException as exc:
		workflow_error = exc

	try:
		await asyncio.to_thread(api.revoke_token, token_name)
	except Exception as exc:
		if workflow_error is None:
			workflow_error = exc
		logger.exception("Could not revoke temporary SonarQube analysis token")

	if workflow_error is not None:
		raise SonarQubeAnalysisError(f"SonarQube scan did not complete: {workflow_error}") from workflow_error

	try:
		mcp_data = await get_analysis_data(
			project_key,
			config=config,
			token=config.require_bootstrap_token(),
		)
	except Exception as exc:
		raise SonarQubeAnalysisError(
			f"Analysis completed, but MCP result retrieval failed: {exc}"
		) from exc

	assert scanner_run is not None and compute_engine is not None
	return {
		"project": {
			"key": project_key,
			"name": project_name,
			"path": str(project_path),
			"language": scanner_run.language,
			"created": project_created,
		},
		"analysis": {
			"scanner_status": "SUCCESS",
			"compute_engine_status": compute_engine["status"],
			"task_id": scanner_run.task_id,
			"analysis_id": compute_engine.get("analysis_id"),
			"quality_gate": mcp_data["quality_gate"],
		},
		"issues": {
			"bugs": mcp_data["bugs"],
			"vulnerabilities": mcp_data["vulnerabilities"],
			"code_smells": mcp_data["code_smells"],
			"other": mcp_data["other_issues"],
		},
		"security_hotspots": mcp_data["security_hotspots"],
		"measures": mcp_data["measures"],
		"duplications": mcp_data["duplications"],
	}


def _demo_identity(project_path: Path) -> tuple[str, str]:
	folder_name = project_path.resolve().name or "local-project"
	project_key = re.sub(r"[^A-Za-z0-9_.:-]+", "-", folder_name).strip("-._:")
	return project_key or "local-project", folder_name


async def _run_demo(args: argparse.Namespace) -> Dict[str, Any]:
	project_path = args.project_path.expanduser().resolve()
	default_key, default_name = _demo_identity(project_path)
	return await analyze_project(
		project_path=project_path,
		project_key=args.project_key or default_key,
		project_name=args.project_name or default_name,
	)


def main() -> int:
	parser = argparse.ArgumentParser(description="Analyze a local project with SonarQube")
	parser.add_argument("project_path", type=Path, help="Path to the project to analyze")
	parser.add_argument("--project-key", help="SonarQube project key (defaults to the folder name)")
	parser.add_argument("--project-name", help="SonarQube project name (defaults to the folder name)")
	args = parser.parse_args()
	logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

	try:
		result = asyncio.run(_run_demo(args))
	except Exception as exc:
		logger.error("SonarQube analysis failed: %s", exc)
		return 1
	print(json.dumps(result, indent=2, default=str))
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
