"""Named refusals raised by the case lifecycle.

Responsible for: the typed refusal carrying a stable code and a human reason.
Must not: log, translate to HTTP, or decide whether a refusal is permanent.
"""


class LifecycleRefusal(Exception):
    """A refusal with a stable machine code and a reason."""

    def __init__(self, code: str, reason: str) -> None:
        super().__init__(f"{code}: {reason}")
        self.code = code
        self.reason = reason


CASE_SUSPENDED = "case_suspended"
CASE_TERMINAL = "case_terminal"
INVALID_TRANSITION = "invalid_transition"
SINGLE_NAME_NOC_REFUSED = "single_name_noc_refused"
CLOCK_NOT_STARTED = "clock_not_started"
NO_HEIRS_TO_NOTICE = "no_heirs_to_notice"
NOT_A_PERMANENT_REFUSAL = "not_a_permanent_refusal"
PERIOD_NOT_CONFIGURED = "period_not_configured"
PERIOD_INVALID = "period_invalid"
UNRECOGNISED_SERVICE_MODE = "unrecognised_service_mode"
