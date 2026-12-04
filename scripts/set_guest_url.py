"""Record the current guest URL for the separate storytelling website.

Usage (from the project root):
  python scripts/set_guest_url.py https://example.trycloudflare.com
  python scripts/set_guest_url.py clear

Writes guest_site_config.json at the repository root (ignored by Git). Only https URLs are accepted.
The primary judging instance is never public, so primary_instance_public is always false.
"""
import json
import os
import sys
from datetime import datetime, timezone
from urllib.parse import urlsplit

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PATH = os.path.join(ROOT, "guest_site_config.json")


def validate(url):
    p = urlsplit(url)
    if p.scheme != "https" or not p.hostname or "." not in p.hostname or p.username or p.password or any(ch.isspace() for ch in url):
        raise SystemExit("The guest URL must be a plain https address, for example https://example.trycloudflare.com")
    return f"https://{p.netloc}{p.path.rstrip('/')}" if p.path not in ("", "/") else f"https://{p.netloc}"


def write(arg, path=PATH):
    url = None if arg == "clear" else validate(arg)
    cfg = {"application": "CONTINUUM Transfer", "guest_url": url,
           "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "access": "Email one time PIN through Cloudflare, invited addresses only",
           "notice": "Non-clinical prototype. Synthetic data only. Each visitor gets a private sandbox that expires.",
           "primary_instance_public": False}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=1)
        f.write("\n")
    return cfg


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/set_guest_url.py https://... | clear")
    c = write(sys.argv[1])
    print(f"Wrote guest_site_config.json with guest_url {c['guest_url']}.")
