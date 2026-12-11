import contextlib
import contextvars
import json
import logging
import re
import sys
from typing import Any

_VALID_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}

REDACTED = "[redacted]"

# RequestId propagated via contextvar for json_log inclusion
request_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_id", default=None
)

# --------------------------------------------------------------------------
# Redaction (F-082)
# --------------------------------------------------------------------------
# Every log line in this application is assembled by json_log or by a stdlib
# logging call. Without a filter the only thing standing between the code and a
# leaked credential is per-call-site discipline, which is not a control: one
# `logger.warning("...", extra={"token": token})` in a new code path and the
# secret is in the log sink, in Sentry, and in anything that tails it.
#
# The filter is deliberately conservative and key-based: it redacts by FIELD
# NAME, not by guessing at values, so it cannot silently mangle a log line that
# merely mentions a word. Value-shaped patterns catch the common case where the
# secret is under an innocuous key ("detail", "error", "exc").

_SENSITIVE_KEY_RE = re.compile(
    r"(?i)(?:^|_)(?:"
    r"password|passwd|pwd|secret|token|api_?key|apikey|auth|authorization|"
    r"credential|credentials|cookie|set_cookie|session_id|jwt|jwt_secret|"
    r"pii_enc_key|smtp_password|client_secret|refresh_token|access_token|"
    r"otp|code|totp|mfa_secret|rfc_secret|private_key|signature"
    r")(?:$|_)"
)

#: Keys whose value is an opaque identifier, not a credential. These are the
#: only fields exempt from the value-shape rules, and only when the value does
#: not look like a credential. Redacting them would make the job/request
#: correlation lines useless, which is the whole point of logging them.
_IDENTIFIER_KEY_RE = re.compile(
    r"(?i)(?:^|_)(?:job_id|request_id|trace_id|correlation_id|span_id|event_id)(?:$|_)"
)

# Values that are unmistakably credentials regardless of the key they sit under.
_CREDENTIAL_VALUE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\$argon2[id]?\$"),  # argon2 PHC string
    re.compile(r"\bpbkdf2_sha256\$"),  # legacy PHC string
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\."),  # JWT
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),  # GitHub token
    re.compile(r"\b(?:sk|ghp|glpat|xox[abps])-[A-Za-z0-9_-]{16,}"),  # vendor tokens
    re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]{12,}=*"),  # Authorization header
)

# The phone shape `services/pii.py` strips before the prompt leaves the
# process (PRIV-001), needed here too so the sink and Sentry drop the same
# spellings (PRIV-002). Duplicated, NOT imported: this module sits below the
# services layer -- `providers.base` imports it, and the
# retrieval-does-not-reach-up contract forbids retrieval reaching services, so
# `logging_config -> services.pii` closes the path
# `retrieval.embedding -> providers.base -> logging_config -> services`
# (`lint-imports` reports it). The two copies are pinned equal by
# `tests/test_privacy_egress_hardening.py::test_log_phone_pattern_matches_the_prompt_recogniser`,
# so a pattern change in one place fails the suite until both agree.
_PII_PHONE_RE = re.compile(
    r"(?<!\d)"
    r"(?:(?:\+|00)?[8\u09ee]{2}[ \-./]?)?"
    r"\(?[0\u09e6]?[ \-./]?"
    r"[1\u09e7][3-9\u09e9-\u09ef]\)?"
    r"(?:[ \-./]?\d){8}"
    r"(?!\d)"
)

# Values that are PII but not credentials. These are checked for every field
# EXCEPT one whose key says "opaque identifier" (F-188): a hex id such as
# `9c12968924894e25` contains an 11-digit run that the phone pattern matched,
# so 3 of 273 logged request_ids arrived as "[redacted]" - the id was lost in
# the very sink used to correlate the client's report with the server's trace.
_PII_VALUE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\+?[0-9]{10,15}"),  # digit runs: phone numbers, NID-like ids
    # Without this the sink kept every separated spelling the prompt redactor
    # already knew about: `01712-345678` was reproduced surviving verbatim into
    # stdout and into Sentry (PRIV-002).
    _PII_PHONE_RE,
)

# Email addresses (guardian PII). Kept out of the tuple above because it is
# the only pattern that needs a precondition and a bounded shape: the previous
# unbounded ``\b[\w.+-]+@[\w-]+\.[\w.]{2,}\b`` re-scanned a long word run from
# every boundary and took 10 s on a 20 000-char adversarial log field (F-076).
# Every quantifier is bounded at the RFC 5321 limits, so the scan is linear.
_EMAIL_VALUE_PATTERN = re.compile(r"\b[\w.+-]{1,64}@[\w-]{1,255}(?:\.[\w-]{1,255}){1,8}\b")

#: Keys whose values are long opaque blobs (tokens) regardless of the word match.
_OPAQUE_KEY_RE = re.compile(r"(?i)(?:^|_)(?:bearer|auth_header|raw|raw_detail)(?:$|_)")


def is_sensitive_key(key: str) -> bool:
    """True when a structured-log field name denotes a secret."""
    return bool(_SENSITIVE_KEY_RE.search(key) or _OPAQUE_KEY_RE.search(key))


def _value_looks_secret(value: str, *, identifier: bool = False) -> bool:
    """True when a string value matches a credential/PII shape.

    The credential patterns run always - a token under a field named
    ``request_id`` is still a token. The phone pattern is skipped when the key
    declared an opaque identifier, because an id is not a phone number and the
    digit-run match turned out to be a false positive (F-188).

    The email check runs only when the value contains an '@', so the common
    log field (an id, a name, an event) pays one subclass check per pattern
    instead of a quadratic scan (F-076).
    """
    if any(pattern.search(value) for pattern in _CREDENTIAL_VALUE_PATTERNS):
        return True
    if not identifier and any(pattern.search(value) for pattern in _PII_VALUE_PATTERNS):
        return True
    return "@" in value and _EMAIL_VALUE_PATTERN.search(value) is not None


# SQLAlchemy renders every bound parameter into ``str(exception)``, and a DB
# error is logged by ``logger.exception`` (middleware.py) and shipped to Sentry
# by ``scrub_sentry_event`` -- so a guardian phone pasted into a question left
# the process inside ``[parameters: ('আমার ফোন 01712-345678',)]``. Redacting by
# value shape alone cannot be the only defence, because the shape may be one
# the patterns miss (the hyphenated spelling was the reproduced case, measured
# 2026-11-10). The section is therefore removed by construction, before any
# shape check, in ``redact_value`` so one hook covers RedactionFilter,
# RedactingFormatter, json_log and Sentry's before_send.
_PARAMETERS_MARKER = "[parameters: "
_PARAMETERS_REDACTED = "[parameters redacted]"


def _strip_bound_parameters(text: str) -> str:
    """Remove SQLAlchemy ``[parameters: ...]`` sections from an error string.

    PRIV-002. Deliberately a two-index ``str.find`` scan and not a regex: the
    text is attacker-influenced (the student's own message is inside the
    parameter list) and can itself contain the literal ``[parameters: ``, and a
    backtracking pattern over repeated markers was measured at 414 ms on a
    48 000-marker field where this scan stays in single-digit milliseconds --
    the ReDoS discipline the other patterns in this module follow (F-076).

    The section ends at the LAST ``]`` on its line, because SQLAlchemy renders
    parameters as a Python literal and a list value carries inner brackets. A
    section with no closing bracket on its line is stripped to end of line: the
    missing bracket means parameter data continues, and keeping it would be
    the leak this exists to stop. ``[SQL: ...]`` and the
    ``(Background on this error ...)`` line carry no data and are kept.
    """
    if _PARAMETERS_MARKER not in text:
        return text
    out: list[str] = []
    pos = 0
    while True:
        start = text.find(_PARAMETERS_MARKER, pos)
        if start < 0:
            out.append(text[pos:])
            return "".join(out)
        out.append(text[pos:start])
        out.append(_PARAMETERS_REDACTED)
        line_end = text.find("\n", start)
        if line_end < 0:
            line_end = len(text)
        close = text.rfind("]", start, line_end)
        pos = line_end if close < 0 else close + 1


def redact_value(value: Any, *, _depth: int = 0, _is_identifier: bool = False) -> Any:
    """Recursively redact a value destined for the log sink.

    Dicts and lists are walked so nested structures (e.g. ``extra={"body":
    {"password": ...}}``) are covered. Anything else is checked against the
    value patterns and replaced whole if it matches. ``_is_identifier`` marks a
    field whose key says "opaque id", which exempts only the identifier shapes.
    """
    if _depth > 6:  # pathological self-referential structure guard
        return REDACTED
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in value.items():
            if isinstance(k, str) and is_sensitive_key(k):
                out[k] = REDACTED
            else:
                out[k] = redact_value(
                    v,
                    _depth=_depth + 1,
                    _is_identifier=isinstance(k, str) and bool(_IDENTIFIER_KEY_RE.search(k)),
                )
        return out
    if isinstance(value, (list, tuple)):
        return [redact_value(v, _depth=_depth + 1) for v in value]
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, str):
        # SQLAlchemy bound parameters are raw field values -- a guardian phone
        # among them (PRIV-002). Stripped here, before the shape checks, so
        # every path through this one function is covered: RedactionFilter,
        # RedactingFormatter, json_log's fields and Sentry's before_send
        # (scrub_sentry_event calls this same hook). Doing it only in
        # RedactingFormatter would leave Sentry leaking -- verified 2026-11-10.
        value = _strip_bound_parameters(value)
        # An identifier field skips the PII patterns, never the credential
        # ones: an id is not a phone number, but a token logged under an
        # id-shaped key is still a token (F-188).
        return REDACTED if _value_looks_secret(value, identifier=_is_identifier) else value
    if isinstance(value, (int, float)):
        return value
    # Any other object could carry a __repr__ that exposes internals, and a
    # structured log line has no need for it. Drop it rather than guess.
    return REDACTED


class RedactionFilter(logging.Filter):
    """Drop credentials from every log record before it is formatted.

    Applied to the ROOT logger's handlers in :func:`configure_logging`, so it
    covers every library that logs into the root logger as well as this
    application's own call sites.
    """

    def filter(self, record: logging.LogRecord) -> bool:  # noqa: A003 - stdlib signature
        if getattr(record, "allow_secret", False):
            # Set only by json_log_secret, which refuses outright in
            # production. Everything else is redacted.
            return True
        if not getattr(record, "fields_redacted", False):
            # json_log redacted each field before serialising, which is the
            # only pass that can see the field names; re-scanning the JSON
            # string can only guess from value shapes and would destroy lines
            # whose ids merely resemble a phone number.
            try:
                record.msg = redact_value(record.msg)
            except Exception:  # never let redaction break logging
                record.msg = REDACTED
        # ``exc_info`` renders a traceback that may embed a repr() of the
        # offending object. The message is already redacted above; the
        # formatted exception text is scrubbed by RedactingFormatter, which
        # runs after the stdlib has created record.exc_text (a filter runs
        # before that, so scrubbing exc_text here was a no-op).
        if record.exc_text:
            record.exc_text = redact_value(record.exc_text)
        return True


class RedactingFormatter(logging.Formatter):
    """A Formatter that redacts the exception text it emits.

    ``RedactionFilter`` runs before ``Formatter.format`` and therefore before
    the stdlib creates ``record.exc_text`` from ``exc_info`` — the traceback of
    every ``logger.exception`` reached the sink unredacted (B-021). Rendering
    the exception here and caching only its redacted form closes that window
    and keeps ``redact_value`` as the single redactor: the stdlib's
    ``format()`` then appends the already-redacted text unchanged.
    """

    def format(self, record: logging.LogRecord) -> str:
        if record.exc_info and not record.exc_text:
            record.exc_text = str(redact_value(super().formatException(record.exc_info)))
        elif record.exc_text:
            # An exc_text cached by an earlier handler may still be raw.
            record.exc_text = str(redact_value(record.exc_text))
        return super().format(record)


class _EncodingSafeStream:
    """A text stream that degrades to escapes instead of losing the line.

    F-131. The handler wrote to ``sys.stdout`` as-is. On Windows that stream
    is cp1252, and this product logs Bengali -- chapter titles, student
    questions, safety refusals. Every such line raised
    ``UnicodeEncodeError`` inside ``StreamHandler.emit``.

    The logging module *swallows* that and writes a "Logging error" traceback
    to stderr, so the record is gone and what an operator sees is a stack
    trace. In a product whose entire purpose is Bengali text, the Bengali log
    lines are precisely the ones that disappear.

    Two layers, because neither alone is enough:

    * ``_utf8_stream`` reconfigures the stream to UTF-8, which is the real
      fix and makes the bytes correct.
    * This wrapper catches what is left -- a stream that cannot be
      reconfigured (a supervisor's pipe, a test ``StringIO``, a Windows
      console) -- and rewrites the line to an ASCII-escaped form that the
      existing encoding can write. The information survives; only the
      human-readable Bengali is lost, and it is recoverable from the escapes.
    """

    def __init__(self, inner) -> None:
        self._inner = inner

    def write(self, text: str):
        try:
            return self._inner.write(text)
        except (UnicodeEncodeError, ValueError):
            return self._inner.write(text.encode("unicode_escape").decode("ascii"))

    def flush(self) -> None:
        flush = getattr(self._inner, "flush", None)
        if flush is not None:
            flush()

    def __getattr__(self, name):  # delegate everything else to the real stream
        return getattr(self._inner, name)


def _utf8_stream(stream):
    """Return ``stream`` reconfigured for UTF-8, if it supports it."""
    reconfigure = getattr(stream, "reconfigure", None)
    if reconfigure is None:
        return stream
    with contextlib.suppress(ValueError, OSError):  # not reconfigurable
        reconfigure(encoding="utf-8", errors="replace")
    return stream


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(_EncodingSafeStream(_utf8_stream(sys.stdout)))
    handler.setFormatter(RedactingFormatter("%(message)s"))
    handler.addFilter(RedactionFilter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    # Belt and braces: a handler added later by another library still gets the
    # filter, because the logger-level filter runs before every handler.
    if not any(isinstance(f, RedactionFilter) for f in root.filters):
        root.addFilter(RedactionFilter())
    resolved = level.strip().upper()
    if resolved not in _VALID_LEVELS:
        resolved = "INFO"
    root.setLevel(getattr(logging, resolved))


def json_log(logger: logging.Logger, level: int, event: str, **fields) -> None:
    """Emit one structured line and include the ambient request ID."""
    _json_log(logger, level, event, True, **fields)


def json_log_without_request_id(logger: logging.Logger, level: int, event: str, **fields) -> None:
    """Emit one structured line without an ambient request identifier."""
    _json_log(logger, level, event, False, **fields)


def _json_log(
    logger: logging.Logger, level: int, event: str, include_request_id: bool, **fields
) -> None:
    """Emit one structured line.

    ``fields`` are redacted *before* serialisation. A ``logging.Filter`` alone
    is not enough here: by the time a filter runs, ``record.msg`` is already a
    JSON string, so key-based redaction can no longer see which value belonged
    to ``password`` and has to fall back on guessing from the value's shape.
    Redacting the mapping first makes the field names authoritative.
    """
    rid = request_id_var.get() if include_request_id else None
    if rid:
        fields.setdefault("request_id", rid)
    # OPS-11: self-describing envelope (ts/level/service) so log pipelines
    # and cross-process (web+worker) correlation do not depend on the
    # container runtime's timestamps alone.
    from datetime import UTC, datetime

    safe = {
        "event": event,
        "ts": datetime.now(UTC).isoformat(),
        "level": logging.getLevelName(level),
        "service": "bangla-gpt-api",
        **redact_value(fields),
    }
    # The mapping above is authoritative and already redacted; the record is
    # marked so ``RedactionFilter`` does not run a second, shape-guessing pass
    # over the serialised JSON. That second pass used to replace a whole line
    # with "[redacted]" whenever a value merely *looked* sensitive - a hex
    # request_id containing an 11-digit run matches the phone pattern, so the
    # event name was lost in the sink operators use to correlate a report with
    # the server's trace (F-188's root cause, measured 2026-10-30).
    logger.log(
        level,
        json.dumps(safe, ensure_ascii=False, default=str),
        extra={"fields_redacted": True},
    )


# --------------------------------------------------------------------------
# The one deliberate exception: logging a secret.
# --------------------------------------------------------------------------
# The reset flow prints the single-use token to the console outside production
# so a developer with no SMTP can still complete it. That is a legitimate
# need, but "the only thing stopping the leak is an `if` at one call site" is
# not a control: add a second call site, or move the branch, and a live
# password-reset token goes to the log sink.
#
# So the exemption is centralised and environment-driven instead. `create_app`
# sets the flag from Settings; in production json_log_secret does not emit the
# value at all — it emits the event with the field redacted and a marker
# saying the attempt was blocked.

_secret_logging_allowed = False


def set_secret_logging_allowed(value: bool) -> None:
    """Called once per app build from :func:`bangla_gpt_api.main.create_app`."""
    global _secret_logging_allowed
    _secret_logging_allowed = bool(value)


def secret_logging_allowed() -> bool:
    return _secret_logging_allowed


def json_log_secret(logger: logging.Logger, level: int, event: str, **fields) -> None:
    """Emit a secret verbatim, outside production only.

    In production the value is never written; the event still fires, carrying
    ``secret_logging_blocked: true`` and a redacted field, so the attempt is
    visible rather than silent.
    """
    if not _secret_logging_allowed:
        json_log(logger, level, event, secret_logging_blocked=True, **fields)
        return
    rid = request_id_var.get()
    if rid:
        fields.setdefault("request_id", rid)
    message = json.dumps({"event": event, **fields}, ensure_ascii=False, default=str)
    record = logger.makeRecord(logger.name, level, "(secret)", 0, message, (), None)
    record.allow_secret = True
    logger.handle(record)
