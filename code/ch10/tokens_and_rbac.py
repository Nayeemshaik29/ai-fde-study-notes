"""Validate a token the way a resource API should (signature via public key, issuer, audience, expiry),
then authorise with roles and scopes. A local key pair plays the identity provider.
Run: python code/ch10/tokens_and_rbac.py"""
import json
import time

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

ISSUER = "https://login.example/tenant-123/v2.0"
AUDIENCE = "api://assistant"

# --- identity provider side ---
private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
public_jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key()))
JWKS = {"keys": [{**public_jwk, "kid": "key-1", "use": "sig", "alg": "RS256"}]}


def issue(**claims) -> str:
    base = {"iss": ISSUER, "aud": AUDIENCE, "exp": int(time.time()) + 600, "sub": "user-1"}
    return jwt.encode(base | claims, private_key, algorithm="RS256", headers={"kid": "key-1"})


# --- your API side: it only ever has the PUBLIC keys ---
def validate(token: str) -> dict:
    kid = jwt.get_unverified_header(token)["kid"]
    key = next(k for k in jwt.PyJWKSet.from_dict(JWKS).keys if k.key_id == kid)
    return jwt.decode(token, key.key, algorithms=["RS256"], audience=AUDIENCE, issuer=ISSUER,
                      options={"require": ["exp", "iss", "aud", "sub"]})


ROLE_PERMISSIONS = {"Reader": {"docs:read"}, "Editor": {"docs:read", "docs:write"}}


def authorise(claims: dict, permission: str) -> bool:
    return any(permission in ROLE_PERMISSIONS.get(r, set()) for r in claims.get("roles", []))


for label, token in {
    "reader": issue(roles=["Reader"]),
    "editor": issue(roles=["Editor"]),
    "token for another API": issue(aud="api://payroll"),
    "wrong issuer": issue(iss="https://evil.example"),
    "expired": issue(exp=int(time.time()) - 60),
}.items():
    try:
        claims = validate(token)
        print(f"{label:22} valid; read={authorise(claims, 'docs:read')} write={authorise(claims, 'docs:write')}")
    except jwt.PyJWTError as exc:
        print(f"{label:22} rejected: {type(exc).__name__}")
