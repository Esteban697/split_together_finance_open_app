"""Deploy the built frontend to Firebase Hosting using the REST API.

Requires an OAuth access token in ACCESS_TOKEN (for local use:
`gcloud auth print-access-token`) or ADC in CI via the auth action.

Usage (repo root):
    python infra/deploy_hosting.py \
      --site-id split-together-app \
      --dist frontend/dist \
      --service splittogether-api \
      --region europe-west1
"""

import argparse
import gzip
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any
from urllib import parse, request

HOSTING_API = "https://firebasehosting.googleapis.com/v1beta1"
UPLOAD_TIMEOUT = 120


class DeployError(RuntimeError):
    pass


def _headers(token: str, project: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "X-Goog-User-Project": project,
        "Content-Type": "application/json",
    }


def _json_request(
    method: str,
    url: str,
    *,
    token: str,
    project: str,
    body: dict[str, Any] | None = None,
) -> Any:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    http_request = request.Request(
        url,
        data=data,
        headers=_headers(token, project),
        method=method,
    )
    try:
        with request.urlopen(http_request, timeout=60) as response:
            payload = response.read().decode("utf-8")
            return json.loads(payload) if payload else {}
    except request.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise DeployError(f"{method} {url} failed with {exc.code}: {detail}") from exc


def _is_publishable(relative: str) -> bool:
    """Keep hidden files and source maps out of the public Hosting site."""
    if relative.endswith(".map"):
        return False
    return not any(part.startswith(".") for part in relative.split("/"))


def _collect_files(dist: Path) -> tuple[dict[str, bytes], dict[str, str]]:
    files: dict[str, bytes] = {}
    hashes: dict[str, str] = {}
    dist_root = dist.resolve()
    for path in sorted(dist.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        if not path.resolve().is_relative_to(dist_root):
            continue
        relative = path.relative_to(dist).as_posix()
        if not _is_publishable(relative):
            continue
        url_path = f"/{relative}"
        compressed = gzip.compress(path.read_bytes(), compresslevel=9, mtime=0)
        files[url_path] = compressed
        hashes[url_path] = hashlib.sha256(compressed).hexdigest()
    if not files:
        raise DeployError(f"No files found in {dist}")
    return files, hashes


def _upload(
    upload_url: str,
    files: dict[str, bytes],
    hashes: dict[str, str],
    required: list[str],
    *,
    token: str,
    project: str,
) -> None:
    by_hash = {hash_value: files[path] for path, hash_value in hashes.items()}
    for hash_value in required:
        compressed = by_hash.get(hash_value)
        if compressed is None:
            raise DeployError(f"Missing local file for hash {hash_value}")
        http_request = request.Request(
            f"{upload_url}/{hash_value}",
            data=compressed,
            headers={
                "Authorization": f"Bearer {token}",
                "X-Goog-User-Project": project,
                "Content-Type": "application/octet-stream",
            },
            method="POST",
        )
        try:
            with request.urlopen(http_request, timeout=UPLOAD_TIMEOUT) as response:
                if response.status != 200:
                    raise DeployError(f"Upload {hash_value} returned {response.status}")
        except request.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise DeployError(f"Upload {hash_value} failed: {exc.code} {detail}") from exc


def deploy(
    *,
    token: str,
    project: str,
    site_id: str,
    dist: Path,
    service_id: str,
    region: str,
) -> dict[str, Any]:
    files, hashes = _collect_files(dist)

    config = {
        "rewrites": [
            {
                "glob": "/api/**",
                "run": {"serviceId": service_id, "region": region},
            },
            {"glob": "**", "path": "/index.html"},
        ],
        "headers": [
            {
                "glob": "**",
                "headers": {
                    "Cache-Control": "no-cache",
                    "X-Content-Type-Options": "nosniff",
                    "X-Frame-Options": "DENY",
                    "Referrer-Policy": "no-referrer",
                    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
                    "Content-Security-Policy": (
                        "frame-ancestors 'none'; base-uri 'self'; object-src 'none'"
                    ),
                    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
                },
            },
            {
                "glob": "/assets/**",
                "headers": {"Cache-Control": "public,max-age=31536000,immutable"},
            },
            {
                "glob": "/manifest.webmanifest",
                "headers": {"Cache-Control": "no-cache"},
            },
        ],
    }

    version = _json_request(
        "POST",
        f"{HOSTING_API}/sites/{site_id}/versions",
        token=token,
        project=project,
        body={"config": config},
    )
    version_name = version["name"]
    version_id = version_name.rsplit("/", 1)[-1]

    populated = _json_request(
        "POST",
        f"{HOSTING_API}/sites/{site_id}/versions/{version_id}:populateFiles",
        token=token,
        project=project,
        body={"files": hashes},
    )
    upload_url = populated["uploadUrl"]
    required = populated.get("uploadRequiredHashes", [])
    _upload(upload_url, files, hashes, required, token=token, project=project)

    _json_request(
        "PATCH",
        f"{HOSTING_API}/sites/{site_id}/versions/{version_id}?update_mask=status",
        token=token,
        project=project,
        body={"status": "FINALIZED"},
    )

    release = _json_request(
        "POST",
        f"{HOSTING_API}/sites/{site_id}/releases?"
        + parse.urlencode({"versionName": version_name}),
        token=token,
        project=project,
    )

    return {
        "site": site_id,
        "url": f"https://{site_id}.web.app",
        "version": version_name,
        "release": release["name"],
        "files": len(files),
        "uploaded": len(required),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Deploy a directory to Firebase Hosting.")
    parser.add_argument("--site-id", default="split-together-app")
    parser.add_argument("--project", default="split-together-app")
    parser.add_argument("--dist", type=Path, default=Path("frontend/dist"))
    parser.add_argument("--service", default="splittogether-api")
    parser.add_argument("--region", default="europe-west1")
    args = parser.parse_args()

    token = os.environ.get("ACCESS_TOKEN")
    if not token:
        print("ACCESS_TOKEN is required (OAuth access token).", file=sys.stderr)
        raise SystemExit(1)
    if not args.dist.is_dir():
        print(f"Missing build directory: {args.dist}", file=sys.stderr)
        raise SystemExit(1)

    result = deploy(
        token=token,
        project=args.project,
        site_id=args.site_id,
        dist=args.dist,
        service_id=args.service,
        region=args.region,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except DeployError as exc:
        print(f"Deployment failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
