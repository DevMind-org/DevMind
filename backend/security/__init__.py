"""Backend security middleware and controls."""

from backend.security.approval import (
    ApprovalRequiredError,
    ApprovalRequest,
    ApprovalStore,
    approval_store,
    configure_approval_session_factory,
    create_approval_request,
)
from backend.security.audit import (
    AuditLogger,
    configure_audit_session_factory,
    create_audit_logger,
)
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
    "configure_approval_session_factory",
    "configure_audit_session_factory",
    "create_approval_request",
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
