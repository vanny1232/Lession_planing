import logging
import time
from dataclasses import dataclass
from typing import Any

from django.conf import settings
from django.utils.text import slugify

from .models import User

logger = logging.getLogger(__name__)


def normalize_email(value: str) -> str:
    """Return a normalized lowercase email address."""
    return value.strip().lower()


class GoogleAuthError(Exception):
    """Base exception for Google authentication failures."""


class GoogleAuthConfigurationError(GoogleAuthError):
    """Raised when Google authentication is not configured correctly."""


class GoogleAuthTokenError(GoogleAuthError):
    """Raised when a Google ID token is invalid."""


class GoogleAuthServiceError(GoogleAuthError):
    """Raised when Google token verification is temporarily unavailable."""


@dataclass(frozen=True)
class GoogleIdentity:
    """Normalized Google identity information extracted from an ID token."""

    email: str
    first_name: str
    last_name: str
    full_name: str
    subject: str


class GoogleAuthService:
    """Handle Google ID-token verification and user provisioning."""

    def __init__(self, *, max_retries: int = 3, backoff_base_seconds: int = 1) -> None:
        self.max_retries = max_retries
        self.backoff_base_seconds = backoff_base_seconds

    def authenticate(self, raw_id_token: str) -> tuple[User, bool]:
        """
        Verify a Google ID token and return the matching local user.

        Returns:
            tuple[User, bool]: The authenticated user and whether the account
            was created during this request.
        """
        verified_identity = self._verify_id_token(raw_id_token)
        identity = GoogleIdentity(
            email=normalize_email(verified_identity.email),
            first_name=verified_identity.first_name,
            last_name=verified_identity.last_name,
            full_name=verified_identity.full_name,
            subject=verified_identity.subject,
        )
        user = User.objects.filter(email__iexact=identity.email).first()

        if user is None:
            user = self._create_user(identity)
            logger.info("Created teacher account %s with Google auth.", user.email)
            return user, True

        updated_fields = self._update_user_profile(user, identity)
        if updated_fields:
            user.save(update_fields=updated_fields)

        logger.info("Authenticated existing user %s with Google auth.", user.email)
        return user, False

    def _verify_id_token(self, raw_id_token: str) -> GoogleIdentity:
        """
        Verify a Google ID token with retry handling for transient failures.

        Official references:
        - https://google-auth.readthedocs.io/en/latest/reference/google.oauth2.id_token.html
        - https://google-auth.readthedocs.io/en/latest/reference/google.auth.transport.requests.html
        """
        allowed_client_ids = self._get_allowed_client_ids()

        try:
            from google.auth.exceptions import TransportError
            from google.auth.transport.requests import Request
            from google.oauth2 import id_token as google_id_token
        except ImportError as exc:
            raise GoogleAuthConfigurationError(
                "Google auth dependencies are not installed. Add `google-auth` "
                "and `requests` to the environment and restart the server."
            ) from exc

        for attempt in range(self.max_retries):
            try:
                claims = google_id_token.verify_oauth2_token(
                    raw_id_token,
                    Request(),
                )
                return self._build_identity_from_claims(claims, allowed_client_ids)
            except TransportError as exc:
                if attempt == self.max_retries - 1:
                    logger.exception(
                        "Google token verification failed after %s attempts.",
                        self.max_retries,
                    )
                    raise GoogleAuthServiceError(
                        "Google token verification is temporarily unavailable. "
                        "Please try again."
                    ) from exc

                delay = self.backoff_base_seconds * (2**attempt)
                logger.warning(
                    "Transient Google auth verification error on attempt %s/%s. "
                    "Retrying in %ss.",
                    attempt + 1,
                    self.max_retries,
                    delay,
                )
                time.sleep(delay)
            except ValueError as exc:
                raise GoogleAuthTokenError("Invalid Google ID token.") from exc

        raise GoogleAuthServiceError(
            "Google token verification is temporarily unavailable. Please try again."
        )

    def _build_identity_from_claims(
        self,
        claims: dict[str, Any],
        allowed_client_ids: set[str],
    ) -> GoogleIdentity:
        """Validate Google claims and convert them into a normalized identity."""
        audience = str(claims.get("aud", "")).strip()
        if audience not in allowed_client_ids:
            raise GoogleAuthTokenError("Google ID token audience is not allowed.")

        issuer = str(claims.get("iss", "")).strip()
        if issuer not in {"accounts.google.com", "https://accounts.google.com"}:
            raise GoogleAuthTokenError("Google ID token issuer is not valid.")

        email = normalize_email(str(claims.get("email", "")))
        if not email:
            raise GoogleAuthTokenError(
                "Google account did not provide an email address."
            )
        if not claims.get("email_verified", False):
            raise GoogleAuthTokenError("Google account email is not verified.")

        return GoogleIdentity(
            email=email,
            first_name=str(claims.get("given_name", "")).strip(),
            last_name=str(claims.get("family_name", "")).strip(),
            full_name=str(claims.get("name", "")).strip(),
            subject=str(claims.get("sub", "")).strip(),
        )

    def _get_allowed_client_ids(self) -> set[str]:
        """Return configured Google OAuth client IDs."""
        client_ids = {
            str(client_id).strip()
            for client_id in getattr(settings, "GOOGLE_OAUTH_CLIENT_IDS", [])
            if str(client_id).strip()
        }
        if not client_ids:
            raise GoogleAuthConfigurationError(
                "GOOGLE_OAUTH_CLIENT_IDS is not configured."
            )
        return client_ids

    def _create_user(self, identity: GoogleIdentity) -> User:
        """Create a local teacher account for a verified Google identity."""
        return User.objects.create_user(
            username=self._generate_unique_username(identity),
            email=identity.email,
            first_name=identity.first_name,
            last_name=identity.last_name,
            password=None,
            role=User.Roles.TEACHER,
        )

    def _update_user_profile(self, user: User, identity: GoogleIdentity) -> list[str]:
        """Backfill missing profile fields from Google claims."""
        updated_fields: list[str] = []

        if user.email != identity.email:
            user.email = identity.email
            updated_fields.append("email")

        if not user.first_name and identity.first_name:
            user.first_name = identity.first_name
            updated_fields.append("first_name")

        if not user.last_name and identity.last_name:
            user.last_name = identity.last_name
            updated_fields.append("last_name")

        return updated_fields

    def _generate_unique_username(self, identity: GoogleIdentity) -> str:
        """Generate a unique username from the Google identity."""
        base_username = (
            slugify(identity.email.split("@", maxsplit=1)[0])
            or slugify(identity.full_name)
            or "teacher"
        )
        candidate = base_username[:150]
        suffix = 1

        while User.objects.filter(username__iexact=candidate).exists():
            suffix_text = f"-{suffix}"
            trimmed_base = base_username[: 150 - len(suffix_text)] or "teacher"
            candidate = f"{trimmed_base}{suffix_text}"
            suffix += 1

        return candidate
