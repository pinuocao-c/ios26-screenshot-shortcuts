"""Sign an unsigned .shortcut through the official Cherri Playground.

The Playground converts the plist to an Apple-signed AEA container. This helper
uses the same /sign request as the web interface and verifies the AEA1 header.
Install the only third-party dependency with: pip install curl-cffi
"""

import argparse
import base64
import json
import plistlib
from pathlib import Path
from urllib.parse import unquote, urljoin

from curl_cffi import requests


PLAYGROUND = "https://playground.cherrilang.org/"


def unsigned_xml(path: Path) -> str:
    plist = plistlib.loads(path.read_bytes())
    return plistlib.dumps(
        plist,
        fmt=plistlib.FMT_XML,
        sort_keys=False,
    ).decode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--name",
        required=True,
        help="Shortcut name without the .shortcut extension",
    )
    args = parser.parse_args()

    session = requests.Session(impersonate="chrome")
    landing = session.get(PLAYGROUND, timeout=30)
    landing.raise_for_status()
    xsrf = session.cookies.get("XSRF-TOKEN")
    if not xsrf:
        raise RuntimeError("Cherri Playground did not issue an XSRF token")

    response = session.post(
        urljoin(PLAYGROUND, "sign"),
        json={"name": args.name, "data": unsigned_xml(args.input)},
        headers={
            "Accept": "application/json, text/plain, */*",
            "Origin": PLAYGROUND.rstrip("/"),
            "Referer": PLAYGROUND,
            "X-Requested-With": "XMLHttpRequest",
            "X-XSRF-TOKEN": unquote(xsrf),
        },
        timeout=180,
    )
    response.raise_for_status()

    try:
        payload = response.json()
    except ValueError:
        payload = response.text.strip()
    if not isinstance(payload, str):
        raise RuntimeError(
            f"Unexpected signing response: {json.dumps(payload)[:500]}"
        )

    if payload.startswith("data:"):
        header, encoded = payload.split(",", 1)
        if ";base64" not in header:
            raise RuntimeError(f"Unsupported data URL: {header}")
        signed = base64.b64decode(encoded)
    else:
        download = session.get(urljoin(PLAYGROUND, payload), timeout=60)
        download.raise_for_status()
        signed = download.content

    if not signed.startswith(b"AEA1"):
        raise RuntimeError("Signing response is not an Apple AEA shortcut")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(signed)
    print(f"signed={args.output} bytes={len(signed)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
