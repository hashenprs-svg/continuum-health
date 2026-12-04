"""The credential demo and the protocol example run on the same core."""
import os
import sys

from continuum.core.db import connect

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "examples")))
import credential_demo  # noqa: E402
import protocol_demo  # noqa: E402


def test_credential_demo():
    r = credential_demo.run(connect(":memory:"), out=lambda *_: None)
    assert r["shared_reviewed_blocks"] == 4
    assert r["missing_a"] == ["scope_of_practice_letter"] and r["missing_b"] == ["immunisation"]
    assert r["refs_a"] == ["ref1", "ref2"] and r["refs_b"] == ["ref1"]
    assert [e["kind"] for e in r["scoped_review_exception_b"]] == ["review_out_of_scope"]
    assert r["stale_after_expiry"] == ["hospital_a"]
    assert r["missing_a_after_expiry"] == ["indemnity_insurance", "scope_of_practice_letter"]


def test_protocol_demo():
    r = protocol_demo.run(connect(":memory:"), out=lambda *_: None)
    assert r["a_passages"] == ["Synthetic passage A. Contact the on call registrar through switchboard extension 4000."]
    assert r["b_passages"] == ["Synthetic passage B. Page the duty consultant through the operator."]
    assert "Version: 3 | Page: 12" in r["a_provenance"] and r["verbatim"]
    assert r["stale_after_revision"] == ["reader_a"] and "Version: 4" in r["a_after_revision"]
    assert r["stale_after_dispute"] == ["reader_b"]
