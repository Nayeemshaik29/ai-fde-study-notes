"""Development tokens only. Production uses the company identity provider (chapter 10).

Make one:  JWT_SECRET=... python -m support.auth cust-asha customer
"""
import os
import sys
import time

import jwt

AUDIENCE = "support-agent"


def issue(secret: str, user: str, role: str, seconds: int = 3600) -> str:
    return jwt.encode({"sub": user, "role": role, "aud": AUDIENCE, "exp": int(time.time()) + seconds},
                      secret, algorithm="HS256")


def verify(secret: str, token: str) -> dict:
    return jwt.decode(token, secret, algorithms=["HS256"], audience=AUDIENCE,
                      options={"require": ["sub", "role", "exp", "aud"]})


if __name__ == "__main__":
    print(issue(os.environ["JWT_SECRET"], sys.argv[1], sys.argv[2]))
