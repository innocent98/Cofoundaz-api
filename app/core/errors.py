from typing import Any

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.envelope import error_response


class AppError(Exception):
    code = "APP_ERROR"
    message = "Something went wrong."
    http_status = 400

    def __init__(
        self,
        code: str | None = None,
        message: str | None = None,
        http_status: int | None = None,
        field_errors: list[dict[str, Any]] | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        self.code = code or self.code
        self.message = message or self.message
        self.http_status = http_status or self.http_status
        self.field_errors = field_errors or []
        # Extra machine-readable members merged into the `error` object (e.g.
        # `retry_after_seconds` on a 429). `retry_after_seconds` also becomes a Retry-After header.
        self.extra = extra or {}
        super().__init__(self.message)


class EmailTaken(AppError):  # noqa: N818
    code, http_status = "EMAIL_TAKEN", 409
    message = "That email already has an account. Log in instead?"


class WeakPassword(AppError):  # noqa: N818
    code, http_status = "WEAK_PASSWORD", 422
    message = "Add a number and make it at least 8 characters."


class PasswordTooLong(AppError):  # noqa: N818
    # bcrypt consumes only the first 72 bytes of a secret. Passwords over that
    # length were previously accepted and SILENTLY TRUNCATED, so two passwords
    # sharing a 72-byte prefix logged into the same account. Rejecting at the
    # boundary stops that population from growing; already-stored hashes are
    # unaffected and still verify (app/core/security.py truncates on verify).
    # Set-password paths only -- never applied to login, which must keep
    # accepting the long passwords existing users already have.
    code, http_status = "PASSWORD_TOO_LONG", 422
    message = "That password is too long. Emoji and accented letters take up extra room."


class EmailDeliveryFailed(AppError):  # noqa: N818
    # The mail provider refused or never answered (unverified sending domain, quota,
    # outage). 503 because it is the server's dependency failing, and it is retryable.
    # Raised by the email backends; endpoints whose response must not reveal whether an
    # account exists (forgot, verify/resend) catch it instead of letting it propagate.
    code, http_status = "EMAIL_DELIVERY_FAILED", 503
    message = "We couldn't send the email right now. Please try again in a few minutes."


class InvalidCredentials(AppError):  # noqa: N818
    code, http_status = "INVALID_CREDENTIALS", 401
    message = "That email and password don't match."


def _minutes(seconds: int) -> int:
    return max(1, -(-seconds // 60))


class AccountLocked(AppError):  # noqa: N818
    """Too many failed sign-ins for this (email, IP). The same answer for an unknown email."""

    code, http_status = "ACCOUNT_LOCKED", 429
    message = "Too many attempts. Try again in a few minutes or reset your password."

    def __init__(self, retry_after_seconds: int | None = None) -> None:
        if retry_after_seconds is None:
            super().__init__()
            return
        m = _minutes(retry_after_seconds)
        unit = "minute" if m == 1 else "minutes"
        super().__init__(
            message=f"Too many attempts. Try again in {m} {unit} or reset your password.",
            extra={"retry_after_seconds": retry_after_seconds},
        )


class RateLimited(AppError):  # noqa: N818
    """A per-route limit on the auth surface (sign-up, forgot, resend, login per IP)."""

    code, http_status = "RATE_LIMITED", 429
    message = "Too many requests. Slow down a moment."

    def __init__(self, retry_after_seconds: int) -> None:
        m = _minutes(retry_after_seconds)
        unit = "minute" if m == 1 else "minutes"
        super().__init__(
            message=f"Too many requests. Try again in {m} {unit}.",
            extra={"retry_after_seconds": retry_after_seconds},
        )


class TokenInvalid(AppError):  # noqa: N818
    code, http_status = "TOKEN_INVALID", 400
    message = "That link is invalid or has expired."


class MfaInvalidCode(AppError):  # noqa: N818
    code, http_status = "MFA_INVALID_CODE", 401
    message = "That code isn't right. Try again."


class MfaTicketExpired(AppError):  # noqa: N818
    """The sign-in step between password and code is gone: timed out, used up, or too many
    wrong codes. The only way forward is to log in again."""

    code, http_status = "MFA_TICKET_EXPIRED", 401
    message = "Your sign-in timed out. Log in again."


class CsrfRejected(AppError):  # noqa: N818
    code, http_status = "CSRF_REJECTED", 403
    message = "This request didn't come from the Cofoundaz app."


class JournalNotConfigured(AppError):  # noqa: N818
    code, http_status = "JOURNAL_NOT_CONFIGURED", 500
    message = "Journal storage is not configured on the server."


class JournalContentUnreadable(AppError):  # noqa: N818
    # Deliberately vague: neither the ciphertext nor the plaintext may ever appear in an
    # error surfaced to a client or a log.
    code, http_status = "JOURNAL_CONTENT_UNREADABLE", 500
    message = "That entry could not be read."


class FinanceConnectionsNotConfigured(AppError):  # noqa: N818
    code, http_status = "FINANCE_CONNECTIONS_NOT_CONFIGURED", 503
    message = "Payment connections are not configured on the server."


class MonoNotConfigured(AppError):  # noqa: N818
    code, http_status = "MONO_NOT_CONFIGURED", 503
    message = "Bank connections are not configured on the server."


class FinanceConnectionUnreadable(AppError):  # noqa: N818
    # Deliberately vague: neither the ciphertext nor the secret may appear in an error.
    code, http_status = "FINANCE_CONNECTION_UNREADABLE", 500
    message = "That payment connection could not be read."


class CalendarSyncNotConfigured(AppError):  # noqa: N818
    code, http_status = "CALENDAR_SYNC_NOT_CONFIGURED", 503
    message = "Calendar sync is not configured on the server."


class CalendarConnectionUnreadable(AppError):  # noqa: N818
    # Deliberately vague: neither the ciphertext nor a token may appear in an error.
    code, http_status = "CALENDAR_CONNECTION_UNREADABLE", 500
    message = "That calendar connection could not be read."


class FeatureNotEnabled(AppError):  # noqa: N818
    code, http_status = "FEATURE_NOT_ENABLED", 501
    message = "This feature isn't available yet."


class Forbidden(AppError):  # noqa: N818
    code, http_status = "FORBIDDEN", 403
    message = "You don't have permission to do that."


class NotFound(AppError):  # noqa: N818
    code, http_status = "NOT_FOUND", 404
    message = "Not found."


class OnboardingIncomplete(AppError):  # noqa: N818
    code, http_status = "ONBOARDING_INCOMPLETE", 422
    message = "A few things are still needed before we can build your workspace."


class OnboardingAlreadyComplete(AppError):  # noqa: N818
    code, http_status = "ONBOARDING_ALREADY_COMPLETE", 409
    message = "Onboarding is already complete."


class InviteEmailMismatch(AppError):  # noqa: N818
    code, http_status = "INVITE_EMAIL_MISMATCH", 403
    message = "This invitation was sent to a different email address."


class AlreadyMember(AppError):  # noqa: N818
    code, http_status = "ALREADY_MEMBER", 409
    message = "That person is already on this workspace."


class CanvasVersionConflict(AppError):  # noqa: N818
    code, http_status = "CANVAS_VERSION_CONFLICT", 409
    message = "This canvas was changed elsewhere. Refresh and try again."


class BriefVersionConflict(AppError):  # noqa: N818
    code, http_status = "BRIEF_VERSION_CONFLICT", 409
    message = "Your idea brief was changed elsewhere. Reload and reapply your edits."


class DocumentVersionConflict(AppError):  # noqa: N818
    code, http_status = "DOCUMENT_VERSION_CONFLICT", 409
    message = "This document was changed elsewhere. Reload and reapply your edits."


class SuggestionNotPending(AppError):  # noqa: N818
    code, http_status = "SUGGESTION_NOT_PENDING", 409
    message = "This suggestion has already been resolved."


class SignatureNotActive(AppError):  # noqa: N818
    code, http_status = "SIGNATURE_NOT_ACTIVE", 409
    message = "This signature request is already complete or cancelled."


class FileHasSignatureRequests(AppError):  # noqa: N818
    code, http_status = "FILE_HAS_SIGNATURE_REQUESTS", 409
    message = "This file has signature requests, so it can't be deleted."


class FolderNotEmpty(AppError):  # noqa: N818
    code, http_status = "FOLDER_NOT_EMPTY", 409
    message = "This folder still has documents or files in it."


class FolderExists(AppError):  # noqa: N818
    code, http_status = "FOLDER_EXISTS", 409
    message = "A folder with that name already exists here."


class GrantExists(AppError):  # noqa: N818
    code, http_status = "GRANT_EXISTS", 409
    message = "This person already has access to the document."


class NotInTrash(AppError):  # noqa: N818
    code, http_status = "NOT_IN_TRASH", 409
    message = "Move it to the trash first."


class FileNotClean(AppError):  # noqa: N818
    code, http_status = "FILE_NOT_CLEAN", 409
    message = "This file hasn't passed the security scan, so it can't be sent or shared yet."


class AiBudgetExhausted(AppError):  # noqa: N818
    code, http_status = "AI_BUDGET_EXHAUSTED", 429
    message = "Today's AI allowance for this workspace is used up. Try again tomorrow."


class EmailNotVerified(AppError):  # noqa: N818
    code, http_status = "EMAIL_NOT_VERIFIED", 403
    message = "Please verify your email first."


class RecommendationResolved(AppError):  # noqa: N818
    code, http_status = "RECOMMENDATION_RESOLVED", 409
    message = "That recommendation has already been actioned."


class DependencyCycle(AppError):  # noqa: N818
    code, http_status = "DEPENDENCY_CYCLE", 409
    message = "That change would create a dependency loop."


# The staff consoles must look like routes that don't exist to anyone who isn't staff. The guard
# handles auth; these cover what runs before a guard can: the router's 405 for a wrong method and
# the body parser's malformed-JSON error.
_STAFF_PREFIXES = ("/api/v1/admin", "/api/v1/super-admin")


def _is_staff_path(request: Request) -> bool:
    return any(
        request.url.path == p or request.url.path.startswith(p + "/") for p in _STAFF_PREFIXES
    )


def _hidden_404() -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": "Not Found"})


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> Response:
        if exc.status_code == 405 and _is_staff_path(request):
            return _hidden_404()
        return await http_exception_handler(request, exc)

    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        content = error_response(exc.code, exc.message, exc.field_errors)
        content["error"].update(exc.extra)
        retry_after = exc.extra.get("retry_after_seconds")
        return JSONResponse(
            status_code=exc.http_status,
            content=content,
            headers={"Retry-After": str(retry_after)} if retry_after is not None else None,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        if _is_staff_path(request) and any(e["type"] == "json_invalid" for e in exc.errors()):
            return _hidden_404()
        field_errors = [
            {"field": ".".join(str(p) for p in e["loc"] if p != "body"), "message": e["msg"]}
            for e in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=error_response(
                "VALIDATION_ERROR", "Please check the highlighted fields.", field_errors
            ),
        )
