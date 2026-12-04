"""Transfer domain configuration: vocabulary, synthetic requirement templates and policy.

Templates are synthetic examples informed by ISBAR style structured handover. They are not
validated with clinicians. Acknowledgement due times are invented for the demo.
"""

ADMIN = "administrative"
CLIN = "clinical"

PROPERTY_CLASS = {
    "identity": ADMIN, "age": ADMIN, "sex": ADMIN, "weight": CLIN, "location": ADMIN, "destination": ADMIN,
    "reason_for_transfer": CLIN, "clinician_impression": CLIN, "history": CLIN, "observation": CLIN,
    "medication_given": CLIN, "allergy": CLIN, "access": CLIN, "investigations": CLIN, "pending_results": CLIN,
    "infection_precautions": CLIN, "next_of_kin": ADMIN, "referrer_contact": ADMIN, "documents_sent": ADMIN,
}
OBSERVATION_ITEMS = ["bp", "hr", "rr", "spo2", "temp", "gcs"]
ROLES = ["referrer", "coordinator", "retrieval", "receiving"]


def _req(prop, required=True, multi=False):
    return {"property": prop, "multi": multi, "required": required, "consequence": PROPERTY_CLASS[prop], "accept_states": ["reviewed", "disputed"]}


COORDINATOR_TEMPLATE = {
    "label": "Synthetic example template: transfer coordination (ISBAR informed)",
    "requirements": [_req("identity"), _req("age"), _req("sex"), _req("location"), _req("destination"), _req("reason_for_transfer"),
                     _req("referrer_contact"), _req("next_of_kin"), _req("infection_precautions", required=False),
                     _req("documents_sent", required=False)],
}
RETRIEVAL_TEMPLATE = {
    "label": "Synthetic example template: retrieval team (ISBAR informed)",
    "requirements": [_req("identity"), _req("age"), _req("sex"), _req("weight"), _req("location"), _req("destination"),
                     _req("reason_for_transfer"), _req("clinician_impression"), _req("observation", multi=True),
                     _req("medication_given", multi=True, required=False), _req("allergy"), _req("access"),
                     _req("infection_precautions", required=False), _req("referrer_contact")],
}
RECEIVING_TEMPLATE = {
    "label": "Synthetic example template: receiving team (ISBAR informed)",
    "requirements": [_req("identity"), _req("age"), _req("sex"), _req("weight"), _req("reason_for_transfer"), _req("clinician_impression"),
                     _req("history", required=False), _req("observation", multi=True), _req("medication_given", multi=True, required=False),
                     _req("allergy"), _req("access"), _req("investigations", required=False), _req("pending_results", required=False),
                     _req("infection_precautions", required=False), _req("next_of_kin"), _req("referrer_contact"),
                     _req("documents_sent", required=False)],
}
TEMPLATES = {"transfer_coordinator": COORDINATOR_TEMPLATE, "transfer_retrieval": RETRIEVAL_TEMPLATE, "transfer_receiving": RECEIVING_TEMPLATE}
PACKAGE_SPECS = [
    {"recipient_role": "coordinator", "template_name": "transfer_coordinator", "label": "Transfer coordinator package"},
    {"recipient_role": "retrieval", "template_name": "transfer_retrieval", "label": "Retrieval team package"},
    {"recipient_role": "receiving", "template_name": "transfer_receiving", "label": "Receiving team package"},
]


def _props(t):
    return [r["property"] for r in t["requirements"]]


TRANSFER_POLICY = {
    "label": "Synthetic demo policy for the transfer workflow",
    "property_class": PROPERTY_CLASS,
    "actions": {
        "referrer": ["view_case", "view_blocks", "view_sources", "view_all_packages", "view_audit", "view_graph", "ingest", "propose",
                     "review", "add_manual", "release", "dispute", "correct", "assign_task", "manage_participants"],
        "coordinator": ["view_case", "view_audit", "view_graph", "open", "ack", "dispute", "assign_task"],
        "retrieval": ["view_case", "open", "ack", "dispute", "assign_task"],
        "receiving": ["view_case", "open", "ack", "dispute", "assign_task", "attest"],
    },
    "visibility": {
        "referrer": "*",
        "coordinator": _props(COORDINATOR_TEMPLATE),
        "retrieval": _props(RETRIEVAL_TEMPLATE),
        "receiving": _props(RECEIVING_TEMPLATE),
    },
    "ack_due_minutes": {"coordinator": 10, "retrieval": 15, "receiving": 30},
    "admin_auto_release": True,
    "auto_release_allowlist": ["next_of_kin", "referrer_contact", "documents_sent"],
    "never_auto_release": ["identity", "age", "sex", "weight", "location", "destination"],
    "bulk_accept_allowlist": ["next_of_kin", "referrer_contact", "documents_sent"],
    "followup_role": "coordinator",
    "rules": {"ack_overdue": "ack_overdue_followup_v1", "auto_release": "admin_auto_release_v1"},
}

ORGS = [
    ("org_wattle", "Wattle Creek Bush Nursing Hospital"),
    ("org_desk", "Statewide Transfer Desk"),
    ("org_scr", "Southern Cross Retrieval"),
    ("org_yarra", "Yarra Bend University Hospital"),
    ("org_other", "Fictional Unrelated Health Service"),
]
USERS = [
    ("u_referrer", "Dr Mira Castellan (demo referrer)", "org_wattle", "referrer"),
    ("u_coord", "Lee Okafor (demo transfer coordinator)", "org_desk", "coordinator"),
    ("u_retrieval", "Dr Ari Benton (demo retrieval team)", "org_scr", "retrieval"),
    ("u_receiving", "Dr Noor Haddad (demo receiving clinician)", "org_yarra", "receiving"),
    ("u_outsider", "Casey Vance (demo user at an unrelated service)", "org_other", None),
]


# Policy version 1 as first issued (no bulk accept allowlist). The seed stores it, then version 2
# (TRANSFER_POLICY above) which adds the explicit bulk_accept_allowlist required by invariant I25.
TRANSFER_POLICY_V1 = {k: v for k, v in TRANSFER_POLICY.items() if k != "bulk_accept_allowlist"}
