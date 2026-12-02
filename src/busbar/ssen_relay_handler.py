"""Standalone standard-library Lambda handler for allowlisted UK catalogues."""
import base64
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

MAX_BYTES = 4 * 1024 * 1024  # Base64 and metadata must fit Invoke's 6 MB limit.
SOURCE = "https://data-api.ssen.co.uk/catalog.rdf"  # Default preserves existing invocations.
NGED_SOURCE = "https://connecteddata.nationalgrid.co.uk/catalog.rdf"
ALLOWED_HOSTS = frozenset(urlsplit(source).netloc for source in (SOURCE, NGED_SOURCE))


def validate_url(url, *, source=None):
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.netloc not in ALLOWED_HOSTS
            or parts.path != "/catalog.rdf" or parts.fragment):
        raise ValueError("Only the allowlisted HTTPS catalogue endpoints are allowed")
    if source is not None and parts.netloc != urlsplit(source).netloc:
        raise ValueError("Cross-source catalogue redirects are not allowed")
    query = parse_qs(parts.query, keep_blank_values=True, strict_parsing=True)
    if parts.query and (set(query) != {"page"} or len(query["page"]) != 1
                        or not query["page"][0].isascii()
                        or not query["page"][0].isdigit()
                        or int(query["page"][0]) < 1):
        raise ValueError("Only a positive page query parameter is allowed")


class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_url(newurl, source=req.full_url if req is not None else None)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def lambda_handler(event, context):
    url = event.get("url", SOURCE)
    validate_url(url)
    request = Request(url, headers={
        "Accept": "application/rdf+xml",
        "User-Agent": "Busbar-catalogue-observer/0.1",
    })
    try:
        response = build_opener(SafeRedirect()).open(request, timeout=60)
    except HTTPError as exc:
        response = exc
    with response:
        content = response.read(MAX_BYTES + 1)
        if len(content) > MAX_BYTES:
            raise ValueError("Catalogue relay response exceeds 4 MiB")
        validate_url(response.url, source=url)
        return {
            "schema_version": 1,
            "status": response.code,
            "final_url": response.url,
            "headers": {name: response.headers.get(name) for name in
                        ("Content-Type", "ETag", "Last-Modified")},
            "body_base64": base64.b64encode(content).decode("ascii"),
        }
