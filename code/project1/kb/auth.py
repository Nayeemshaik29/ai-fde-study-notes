"""Local development tokens. In production, validate tokens from the company identity provider
(RS256, issuer, audience: see chapter 10) and take groups from its claims.

Make a token:  JWT_SECRET=... python -m kb.auth asha staff,hr
"""
import sys
import time

import jwt

AUDIENCE = "kb-assistant"


def issue(secret: str, user: str, groups: list[str], seconds: int = 3600) -> str:
    return jwt.encode({"sub": user, "groups": groups, "aud": AUDIENCE, "exp": int(time.time()) + seconds},
                      secret, algorithm="HS256")


def verify(secret: str, token: str) -> dict:
    return jwt.decode(token, secret, algorithms=["HS256"], audience=AUDIENCE,
                      options={"require": ["sub", "exp", "aud"]})


if __name__ == "__main__":
    import os
    print(issue(os.environ["JWT_SECRET"], sys.argv[1], sys.argv[2].split(",")))
