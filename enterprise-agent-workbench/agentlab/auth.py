"""OIDC authentication for the optional API. Token claims never come from the body."""
import os
import jwt
from .security import Principal


def authenticate(token: str) -> Principal:
    issuer = os.environ["OIDC_ISSUER"]
    audience = os.environ["OIDC_AUDIENCE"]
    jwks_url = os.environ["OIDC_JWKS_URL"]
    if not issuer.startswith("https://") or not jwks_url.startswith("https://"):
        raise ValueError("OIDC endpoints must use TLS.")
    client = jwt.PyJWKClient(jwks_url)
    key = client.get_signing_key_from_jwt(token)
    claims = jwt.decode(token, key.key, algorithms=["RS256"], audience=audience,
                        issuer=issuer, options={"require": ["exp", "iat", "sub", "iss", "aud"]})
    mappings = {"employee": "OIDC_EMPLOYEE_GROUP", "engineer": "OIDC_ENGINEER_GROUP",
                "approver": "OIDC_APPROVER_GROUP"}
    groups = set(claims.get("groups", []))
    roles = tuple(role for role, setting in mappings.items() if os.getenv(setting) in groups)
    if not roles:
        raise PermissionError("No allowed enterprise group is present.")
    return Principal(issuer, claims["sub"], roles)
