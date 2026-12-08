"""The idea behind an Azure SAS or S3 presigned URL: a link that grants one action, for a short time,
checked with a signature. Use the cloud SDK in real systems. Run: python code/ch08/signed_url.py"""
import hashlib
import hmac
import secrets
import time
from urllib.parse import parse_qs, urlencode, urlsplit

KEY = secrets.token_bytes(32)          # only the storage service knows this


def signature(method: str, path: str, expires: int) -> str:
    message = f"{method}\n{path}\n{expires}".encode()
    return hmac.new(KEY, message, hashlib.sha256).hexdigest()


def make_url(method: str, path: str, seconds: int) -> str:
    expires = int(time.time()) + seconds
    query = urlencode({"exp": expires, "sig": signature(method, path, expires)})
    return f"https://files.example{path}?{query}"


def check(method: str, url: str) -> str:
    parts = urlsplit(url)
    query = {k: v[0] for k, v in parse_qs(parts.query).items()}
    if int(query["exp"]) < time.time():
        return "403 expired"
    if not hmac.compare_digest(signature(method, parts.path, int(query["exp"])), query["sig"]):
        return "403 bad signature"
    return "200 ok"


link = make_url("GET", "/invoices/acme/42.pdf", 300)
print("read the file        :", check("GET", link))
print("try to delete it     :", check("DELETE", link))
print("change to globex file:", check("GET", link.replace("/acme/", "/globex/")))
print("old link             :", check("GET", make_url("GET", "/invoices/acme/42.pdf", -1)))
