import logging
import os
import re
import subprocess
import tempfile
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from .config import SONARQUBE_CONFIG, SonarQubeConfig
from .sonar_api import SonarQubeAPI


logger = logging.getLogger(__name__)

LANGUAGE_EXTENSIONS = {
	"Python": {".py"},
	"JavaScript": {".js", ".jsx", ".mjs", ".cjs"},
	"TypeScript": {".ts", ".tsx"},
	"Java": {".java"},
	"Kotlin": {".kt", ".kts"},
	"Go": {".go"},
	"Ruby": {".rb"},
	"PHP": {".php"},
	"C#": {".cs"},
	"C++": {".cc", ".cpp", ".cxx", ".hpp", ".hh", ".hxx"},
	"C": {".c", ".h"},
}
IGNORED_DIRECTORIES = {
	".git", ".hg", ".svn", ".venv", "venv", "node_modules", "dist", "build",
	"target", ".scannerwork", "__pycache__",
}
TEST_DIRECTORY_NAMES = {"test", "tests", "__tests__"}


class ScannerError(RuntimeError):
	pass


@dataclass(frozen=True)
class ScannerRun:
	task_id: str
	language: str


def _source_files(project_path: Path) -> Iterable[Path]:
	for root, directories, files in os.walk(project_path):
		directories[:] = sorted(
			directory
			for directory in directories
			if directory not in IGNORED_DIRECTORIES and not directory.startswith(".")
		)
		for filename in files:
			yield Path(root) / filename


def detect_project_language(project_path: Path) -> str:
	counts: Counter[str] = Counter()
	extension_languages = {
		extension: language
		for language, extensions in LANGUAGE_EXTENSIONS.items()
		for extension in extensions
	}
	for source_file in _source_files(project_path):
		language = extension_languages.get(source_file.suffix.lower())
		if language:
			counts[language] += 1
	if not counts:
		return "Unknown"
	most_common = counts.most_common()
	if len(most_common) > 1 and most_common[0][1] == most_common[1][1]:
		return "Polyglot"
	return most_common[0][0]


def _find_test_directories(project_path: Path) -> List[str]:
	test_directories = []
	for root, directories, _ in os.walk(project_path):
		directories[:] = sorted(
			directory
			for directory in directories
			if directory not in IGNORED_DIRECTORIES and not directory.startswith(".")
		)
		current = Path(root)
		if current != project_path and current.name.lower() in TEST_DIRECTORY_NAMES:
			test_directories.append(current.relative_to(project_path).as_posix())
	return sorted(test_directories)


def _coverage_reports(project_path: Path, language: str) -> List[str]:
	candidates = {
		"Python": ["coverage.xml", "coverage/coverage.xml", "reports/coverage.xml"],
		"JavaScript": ["coverage/lcov.info", "lcov.info"],
		"TypeScript": ["coverage/lcov.info", "lcov.info"],
		"Java": ["target/site/jacoco/jacoco.xml", "build/reports/jacoco/test/jacocoTestReport.xml"],
	}.get(language, [])
	return [path for path in candidates if (project_path / path).is_file()]


def build_scanner_properties(
	project_path: Path,
	project_key: str,
	project_name: str,
	language: Optional[str] = None,
	metadata_path: Optional[Path] = None,
) -> Dict[str, str]:
	project_path = project_path.resolve()
	language = language or detect_project_language(project_path)
	properties = {
		"sonar.projectKey": project_key,
		"sonar.projectName": project_name,
		"sonar.projectBaseDir": str(project_path),
		"sonar.sources": ".",
		"sonar.sourceEncoding": "UTF-8",
		"sonar.exclusions": ",".join(
			["**/.git/**", "**/.venv/**", "**/venv/**", "**/node_modules/**", "**/build/**", "**/dist/**", "**/target/**"]
		),
	}
	test_directories = _find_test_directories(project_path)
	if test_directories:
		properties["sonar.tests"] = ",".join(test_directories)
		properties["sonar.exclusions"] += "," + ",".join(
			f"**/{directory}/**" for directory in test_directories
		)
	reports = _coverage_reports(project_path, language)
	coverage_property = {
		"Python": "sonar.python.coverage.reportPaths",
		"JavaScript": "sonar.javascript.lcov.reportPaths",
		"TypeScript": "sonar.javascript.lcov.reportPaths",
		"Java": "sonar.coverage.jacoco.xmlReportPaths",
	}.get(language)
	if reports and coverage_property:
		properties[coverage_property] = ",".join(reports)
	if metadata_path is not None:
		properties["sonar.scanner.metadataFilePath"] = str(metadata_path)
	return properties


def _read_task_id(metadata_path: Path) -> str:
	if not metadata_path.is_file():
		raise ScannerError("SonarScanner completed without producing analysis task metadata")
	metadata = {}
	for line in metadata_path.read_text(encoding="utf-8").splitlines():
		if "=" in line:
			key, value = line.split("=", 1)
			metadata[key.strip()] = value.strip()
	task_id = metadata.get("ceTaskId")
	if not task_id:
		raise ScannerError("SonarScanner metadata did not include a Compute Engine task ID")
	return task_id


def run_scanner(
	project_path: Path,
	project_key: str,
	project_name: str,
	analysis_token: str,
	config: SonarQubeConfig = SONARQUBE_CONFIG,
) -> ScannerRun:
	project_path = project_path.resolve()
	if not project_path.is_dir():
		raise ValueError(f"Project directory does not exist: {project_path}")
	if not analysis_token:
		raise ValueError("A project-scoped SonarQube analysis token is required")
	language = detect_project_language(project_path)
	with tempfile.TemporaryDirectory(prefix="sonar-analysis-") as temporary_directory:
		metadata_path = Path(temporary_directory) / "report-task.txt"
		properties = build_scanner_properties(
			project_path,
			project_key,
			project_name,
			language=language,
			metadata_path=metadata_path,
		)
		command = [
			config.scanner_command,
			*[f"-D{key}={value}" for key, value in properties.items()],
		]
		environment = os.environ.copy()
		environment.pop("SONARQUBE_BOOTSTRAP_TOKEN", None)
		environment.pop("SONARQUBE_TOKEN", None)
		environment["SONAR_HOST_URL"] = config.url
		environment["SONAR_TOKEN"] = analysis_token
		logger.info("Starting SonarScanner for %s (%s)", project_key, language)
		try:
			completed = subprocess.run(
				command,
				cwd=project_path,
				env=environment,
				capture_output=True,
				text=True,
				timeout=config.scanner_timeout_seconds,
				check=False,
				shell=False,
			)
		except subprocess.TimeoutExpired as exc:
			raise ScannerError(
				f"SonarScanner timed out after {config.scanner_timeout_seconds} seconds"
			) from exc
		except OSError as exc:
			raise ScannerError(
				f"Could not launch SonarScanner ({config.scanner_command}): {exc}"
			) from exc

		if completed.returncode != 0:
			output = (completed.stdout or "") + "\n" + (completed.stderr or "")
			output = re.sub(re.escape(analysis_token), "[REDACTED]", output)
			detail = output.strip()[-3000:]
			raise ScannerError(
				f"SonarScanner exited with code {completed.returncode}"
				+ (f":\n{detail}" if detail else "")
			)
		task_id = _read_task_id(metadata_path)
	logger.info("SonarScanner submitted Compute Engine task %s", task_id)
	return ScannerRun(task_id=task_id, language=language)


def wait_for_analysis(
	api: SonarQubeAPI,
	task_id: str,
	config: SonarQubeConfig = SONARQUBE_CONFIG,
) -> Dict[str, Optional[str]]:
	deadline = time.monotonic() + config.analysis_timeout_seconds
	while time.monotonic() < deadline:
		task = api.get_compute_engine_task(task_id)
		status = task.get("status")
		if status == "SUCCESS":
			logger.info("SonarQube analysis task %s completed", task_id)
			return {"status": status, "analysis_id": task.get("analysisId")}
		if status in {"FAILED", "CANCELED"}:
			error_message = task.get("errorMessage") or "no error details provided"
			raise ScannerError(f"SonarQube analysis task {status.lower()}: {error_message}")
		if status not in {"PENDING", "IN_PROGRESS"}:
			raise ScannerError(f"SonarQube returned unexpected analysis status: {status!r}")
		time.sleep(config.poll_interval_seconds)

	raise TimeoutError(
		f"SonarQube analysis task {task_id} did not finish within "
		f"{config.analysis_timeout_seconds} seconds"
	)
