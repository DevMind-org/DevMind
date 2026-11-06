"""Backend security middleware and controls."""

from backend.security.approval import ApprovalRequiredError, ApprovalRequest, ApprovalStore, approval_store
from backend.security.audit import AuditLogger, create_audit_logger
from backend.security.guardrails import (
    find_prompt_injection_signals,
    sanitize_prompt,
    validate_dangerous_output,
    validate_json_payload,
    wrap_untrusted_content,
)
from backend.security.policy import PolicyEngine
from backend.security.secrets import find_secrets, redact_object, redact_text

__all__ = [
    "ApprovalRequiredError",
    "ApprovalRequest",
    "ApprovalStore",
    "approval_store",
    "AuditLogger",
    "PolicyEngine",
    "create_audit_logger",
    "find_prompt_injection_signals",
    "find_secrets",
    "redact_object",
    "redact_text",
    "sanitize_prompt",
    "validate_dangerous_output",
    "validate_json_payload",
    "wrap_untrusted_content",
]
