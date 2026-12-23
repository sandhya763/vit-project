"""Adapter to the SealedPaper authentication module.

The default verifies an HS256 bearer token. To use the existing auth module instead:
    app.dependency_overrides[get_principal] = your_dependency_returning_a_Principal
"""
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import Settings, get_settings

PAPER_GENERATE = "paper:generate"
PAPER_READ = "paper:read"
PAPER_DOWNLOAD = "paper:download"
KEY_GENERATE = "answerkey:generate"
KEY_READ = "answerkey:read"
KEY_DOWNLOAD = "answerkey:download"


@dataclass(frozen=True)
class Principal:
    user_id: str
    institution_id: str
    permissions: frozenset[str]

    def can(self, permission: str) -> bool:
        return permission in self.permissions


_bearer = HTTPBearer(auto_error=False)


def get_principal(cred: HTTPAuthorizationCredentials | None = Depends(_bearer),
                  s: Settings = Depends(get_settings)) -> Principal:
    unauthorised = HTTPException(401, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    if cred is None or len(s.jwt_secret) < 32:
        raise unauthorised
    try:
        claims = jwt.decode(cred.credentials, s.jwt_secret, algorithms=["HS256"],
                            audience=s.jwt_audience, issuer=s.jwt_issuer,
                            options={"require": ["exp", "sub", "aud", "iss"]})
        permissions = claims["permissions"]
        institution = claims["institution_id"]
        if not isinstance(permissions, list) or not isinstance(institution, str) or not institution:
            raise ValueError
        return Principal(str(claims["sub"]), institution, frozenset(permissions))
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        raise unauthorised from None
