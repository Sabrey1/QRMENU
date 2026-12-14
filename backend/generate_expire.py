"""Extend a shop subscription through the protected expiry API."""

import argparse
import getpass
import json
import os
import secrets
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate an expiry-management token or extend a shop expiry.")
    parser.add_argument("--generate-token", action="store_true", help="Generate a new token to store as EXPIRY_MANAGEMENT_TOKEN on the backend")
    parser.add_argument("--api-origin", default=os.getenv("GENERATE_EXPIRE_API_ORIGIN"), help="API origin, for example https://api.example.com")
    parser.add_argument("--tenant-id", type=int, help="Numeric tenant ID to renew")
    parser.add_argument("--months", type=int, default=1, help="Months to add (1-24; default: 1)")
    return parser.parse_args()


def validate_origin(value: str) -> str:
    parsed = urlsplit(value)
    local_hosts = {"localhost", "127.0.0.1", "::1"}
    if parsed.scheme not in {"https", "http"} or not parsed.netloc or parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise ValueError("API origin must be a host URL without a path, query, or fragment")
    if parsed.scheme != "https" and parsed.hostname not in local_hosts:
        raise ValueError("Use HTTPS for remote API origins")
    return value.rstrip("/") + "/v1/api"


def api_request(api_base: str, path: str, *, token: str, body: dict) -> dict:
    headers = {"Accept": "application/json"}
    data = json.dumps(body).encode("utf-8")
    headers["Content-Type"] = "application/json"
    headers["X-Expiry-Management-Token"] = token
    request = Request(api_base + path, data=data, headers=headers)
    try:
        with urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        try:
            payload = json.loads(exc.read().decode("utf-8"))
            detail = payload.get("detail", "Request failed")
        except (ValueError, AttributeError):
            detail = "Request failed"
        raise RuntimeError(f"API returned HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not connect to the API: {exc.reason}") from exc


def main() -> int:
    args = parse_args()
    if args.generate_token:
        print("New expiry-management token (copy it now; it will not be saved):")
        print(secrets.token_urlsafe(48))
        print("Store this exact value as EXPIRY_MANAGEMENT_TOKEN in the backend environment, then restart or redeploy the API.")
        return 0
    if not args.api_origin:
        print("Set --api-origin or GENERATE_EXPIRE_API_ORIGIN.", file=sys.stderr)
        return 2
    if not args.tenant_id or args.tenant_id < 1:
        print("--tenant-id must be a positive tenant ID.", file=sys.stderr)
        return 2
    if not 1 <= args.months <= 24:
        print("--months must be between 1 and 24.", file=sys.stderr)
        return 2

    try:
        api_base = validate_origin(args.api_origin)
        token = os.getenv("EXPIRY_MANAGEMENT_TOKEN") or getpass.getpass("Expiry management token (hidden): ")
        if not token:
            raise RuntimeError("Expiry management token is required.")
        print(f"Add {args.months} month(s) to tenant #{args.tenant_id}?")
        if input("Confirm after payment is verified [y/N]: ").strip().lower() != "y":
            print("No changes made.")
            return 0
        updated = api_request(
            api_base,
            f"/tenants/{args.tenant_id}/generate-expire",
            token=token,
            body={"months": args.months},
        )
        print(f"{updated['name']} ({updated['slug']}) access until: {updated['paid_until']} UTC ({updated['access_status']})")
        return 0
    except (RuntimeError, KeyError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
