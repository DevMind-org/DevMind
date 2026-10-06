import logging
from typing import Any, Dict, Optional, Tuple
from uuid import uuid4

import requests

from .config import SONARQUBE_CONFIG, SonarQubeConfig


logger = logging.getLogger(__name__)


class SonarQubeAPIError(RuntimeError):
	pass


class SonarQubeAPI:
	"""Small authenticated wrapper around the SonarQube Web API."""

	def __init__(
		self,
		config: SonarQubeConfig = SONARQUBE_CONFIG,
		session: Optional[requests.Session] = None,
	) -> None:
		self.config = config
		self.session = session or requests.Session()
		self.session.auth = (config.require_bootstrap_token(), "")
		self.session.headers.update({"Accept": "application/json"})

	def _request(self, method: str, endpoint: str, **kwargs: Any) -> Dict[str, Any]:
		url = f"{self.config.url}/api/{endpoint.lstrip('/')}"
		try:
			response = self.session.request(
				method,
				url,
				timeout=self.config.request_timeout_seconds,
				**kwargs,
			)
			response.raise_for_status()
		except requests.RequestException as exc:
			status = getattr(getattr(exc, "response", None), "status_code", None)
			detail = f" (HTTP {status})" if status else ""
			logger.error("SonarQube API request %s %s failed%s", method, endpoint, detail)
			raise SonarQubeAPIError(
				f"SonarQube API request {method} {endpoint} failed{detail}"
			) from exc

		if not response.content:
			return {}
		try:
			payload = response.json()
		except ValueError as exc:
			raise SonarQubeAPIError(
				f"SonarQube API request {method} {endpoint} returned invalid JSON"
			) from exc
		if not isinstance(payload, dict):
			raise SonarQubeAPIError(
				f"SonarQube API request {method} {endpoint} returned an unexpected response"
			)
		return payload

	def project_exists(self, project_key: str) -> bool:
		payload = self._request(
			"GET",
			"projects/search",
			params={"projects": project_key, "ps": 100},
		)
		return any(
			component.get("key") == project_key
			for component in payload.get("components", [])
		)

	def ensure_project(self, project_key: str, project_name: str) -> bool:
		"""Ensure a private project exists; return True when it was created."""
		if self.project_exists(project_key):
			logger.info("Using existing SonarQube project %s", project_key)
			return False

		try:
			self._request(
				"POST",
				"projects/create",
				data={"project": project_key, "name": project_name, "visibility": "private"},
			)
		except SonarQubeAPIError:
			# A parallel workflow may have created the same project after our lookup.
			if self.project_exists(project_key):
				logger.info("SonarQube project %s was created concurrently", project_key)
				return False
			raise

		logger.info("Created SonarQube project %s", project_key)
		return True

	def create_analysis_token(self, project_key: str) -> Tuple[str, str]:
		token_name = f"se-assistant-{uuid4().hex}"
		payload = self._request(
			"POST",
			"user_tokens/generate",
			data={
				"name": token_name,
				"projectKey": project_key,
				"type": "PROJECT_ANALYSIS_TOKEN",
			},
		)
		token = payload.get("token")
		if not token:
			raise SonarQubeAPIError("SonarQube did not return an analysis token")
		logger.info("Created temporary project analysis token for %s", project_key)
		return token, token_name

	def revoke_token(self, token_name: str) -> None:
		self._request("POST", "user_tokens/revoke", data={"name": token_name})
		logger.info("Revoked temporary SonarQube analysis token")

	def get_compute_engine_task(self, task_id: str) -> Dict[str, Any]:
		payload = self._request(
			"GET",
			"ce/task",
			params={"id": task_id},
		)
		task = payload.get("task")
		if not isinstance(task, dict):
			raise SonarQubeAPIError("SonarQube returned no Compute Engine task")
		return task
