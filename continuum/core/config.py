# SPDX-License-Identifier: Apache-2.0

"""Loading of versioned requirement templates and policies."""
import json

from .errors import Invalid, NotFound
from .util import hash_obj


def load_template(conn, name: str) -> dict:
    r = conn.execute("SELECT * FROM templates WHERE name = ? ORDER BY version DESC LIMIT 1", (name,)).fetchone()
    if r is None:
        raise NotFound(f"template {name}")
    return {"id": r["id"], "name": r["name"], "version": r["version"], "sha256": r["sha256"], "doc": json.loads(r["json"])}


def load_policy(conn, name: str) -> dict:
    r = conn.execute("SELECT * FROM policies WHERE id = ? ORDER BY version DESC LIMIT 1", (name,)).fetchone()
    if r is None:
        raise NotFound(f"policy {name}")
    return {"name": r["id"], "version": r["version"], "sha256": r["sha256"], "doc": json.loads(r["json"])}


def validate_policy(doc: dict) -> None:
    """Invariant I21: only explicitly allowlisted administrative properties can auto release."""
    classes = doc.get("property_class", {})
    never = set(doc.get("never_auto_release", []))
    for p in doc.get("auto_release_allowlist", []):
        if classes.get(p) != "administrative":
            raise Invalid(f"auto release allowlist may only contain administrative properties: {p}")
        if p in never:
            raise Invalid(f"property {p} is on the never auto release list")
    for p in doc.get("bulk_accept_allowlist", []):  # I25
        if classes.get(p) != "administrative":
            raise Invalid(f"bulk accept allowlist may only contain administrative properties: {p}")
        if p in never:
            raise Invalid(f"property {p} is on the never auto release list and cannot be bulk accepted")


def visible_props(policy: dict, role: str) -> set | None:
    """None means every property is visible to this role."""
    v = policy["doc"].get("visibility", {}).get(role)
    if v == "*":
        return None
    return set(v or [])


def is_visible(policy: dict, role: str, prop: str) -> bool:
    v = visible_props(policy, role)
    return v is None or prop in v


def prop_class(policy: dict, prop: str) -> str:
    return policy["doc"].get("property_class", {}).get(prop, "clinical")


def template_hash(doc: dict) -> str:
    return hash_obj(doc)
