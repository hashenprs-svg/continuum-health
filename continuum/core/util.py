# SPDX-License-Identifier: Apache-2.0

"""Small helpers: canonical JSON, hashing, identifiers, time strings."""
import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

TIME_FMT = "%Y-%m-%dT%H:%M:%SZ"


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(data) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def hash_obj(obj) -> str:
    return sha256_hex(canonical(obj))


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(6)}"


def parse_time(s: str) -> datetime:
    return datetime.strptime(s, TIME_FMT).replace(tzinfo=timezone.utc)


def fmt_time(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime(TIME_FMT)


def add_minutes(s: str, minutes: float) -> str:
    return fmt_time(parse_time(s) + timedelta(minutes=minutes))


def loads(s):
    return json.loads(s) if s else None
