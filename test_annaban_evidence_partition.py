import pytest

from annaban_evidence_partition import (
    ResearchRecord,
    ContributorRole,
    EvidenceClass,
    DisagreementStatus,
)


def test_deterministic_content_derived_hash():
    rec_a = ResearchRecord("ANNABAN-001", "Jacob Wayne Kinnaird", ["governance", "ai"], "1.0.0")
    rec_b = ResearchRecord("ANNABAN-001", "Jacob Wayne Kinnaird", ["ai", "governance"], "1.0.0")
    assert rec_a.current_project_hash == rec_b.current_project_hash

    kwargs = dict(
        source=ContributorRole.VIEWER,
        content="Governance gate precedes execution.",
        evidence_class=EvidenceClass.HYPOTHESIS,
        contribution_id="fixed-id-1",
    )
    rec_a.add_contribution(**kwargs)
    rec_b.add_contribution(**kwargs)
    assert rec_a.current_project_hash == rec_b.current_project_hash
    assert rec_a.verify_chain() is True


def test_evidence_promotion_and_shape_validation():
    rec = ResearchRecord("ANNABAN-001", "Jacob Wayne Kinnaird", ["governance"])
    with pytest.raises(ValueError, match="requires a non-empty"):
        rec.add_contribution(ContributorRole.CLAUDE_SIM, "Unsupported verified claim.", EvidenceClass.VERIFIED_FACT)
    with pytest.raises(ValueError, match="Invalid 'evidence_ref' format"):
        rec.add_contribution(
            ContributorRole.GROK_SIM, "Junk reference.", EvidenceClass.VERIFIED_FACT, evidence_ref="trust me"
        )

    c = rec.add_contribution(
        ContributorRole.EXTERNAL_CITATION,
        "Commit identified by a SHA-shaped reference.",
        EvidenceClass.VERIFIED_FACT,
        evidence_ref="4b3893ff1b5a63db4a3c952b31816d041e1fc663",
    )
    assert c.evidence_ref == "4b3893ff1b5a63db4a3c952b31816d041e1fc663"
    assert rec.verify_chain() is True


def test_verify_chain_detects_post_hoc_tampering():
    rec = ResearchRecord("ANNABAN-001", "Jacob Wayne Kinnaird", ["governance"])
    rec.add_contribution(ContributorRole.VIEWER, "Original architectural claim.", EvidenceClass.HYPOTHESIS)
    assert rec.verify_chain() is True
    object.__setattr__(rec._entries[0], "content", "Silently altered claim.")
    assert rec.verify_chain() is False


def test_disagreement_linkage_and_enforced_resolution():
    rec = ResearchRecord("ANNABAN-001", "Jacob Wayne Kinnaird", ["governance"])
    c1 = rec.add_contribution(
        ContributorRole.GEMINI_SIM, "Stage 1 uses role-permissioned REST APIs.", EvidenceClass.HYPOTHESIS
    )
    c2 = rec.add_contribution(
        ContributorRole.DEEPSEEK_SIM, "Prior draft conflated air-gapped and RBAC deployment.", EvidenceClass.HYPOTHESIS
    )
    opened = rec.record_disagreement(c1.contribution_id, c2.contribution_id, "Deployment boundary ambiguity")
    assert opened.status == DisagreementStatus.OPEN

    with pytest.raises(ValueError, match="Invalid 'evidence_ref' format"):
        rec.resolve_disagreement(opened.disagreement_id, resolution_evidence_ref="N/A")

    resolved = rec.resolve_disagreement(
        opened.disagreement_id,
        resolution_evidence_ref="https://github.com/fanfaucet/AnnabanOS/commit/4b3893ff1b5a63db4a3c952b31816d041e1fc663",
        resolution_note="Resolved by separating Stage 1 RBAC from Stage 2 air-gap.",
    )
    assert resolved.status == DisagreementStatus.RESOLVED_WITH_EVIDENCE
    assert rec.verify_chain() is True

    with pytest.raises(ValueError, match="already resolved"):
        rec.resolve_disagreement(
            opened.disagreement_id,
            resolution_evidence_ref="git:4b3893f",
        )

    export = rec.export_audit_record(external_anchor_ref="git:4b3893f")
    assert len(export["disagreements"]) == 1
    assert export["disagreements"][0]["status"] == "resolved_with_evidence"
    assert export["ctm_identity_block"]["chain_verified"] is True
