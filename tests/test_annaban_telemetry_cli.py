import json

import pytest

from annaban import AuditChain, TelemetryRecord, evaluate_batch
from annaban_cli import load_records, main


def test_sample_batch_preserves_j_series_lineage():
    records = [
        TelemetryRecord("J-001", "measured", unit="km", expected_unit="m"),
        TelemetryRecord("J-002", "calculated", parent_ids=["J-001"]),
        TelemetryRecord("J-003", "simulated", claims_external_verification=True),
    ]
    _, dispositions, results = evaluate_batch(records)
    assert list(results) == ["J-001", "J-002", "J-003"]
    assert "unit mismatch" in " ".join(results["J-001"].findings)
    assert any("parent J-001 requires review" in item for item in results["J-002"].findings)
    assert dispositions["J-003"].startswith("REJECT")


def test_jsonl_rejects_non_object_and_malformed_rows(tmp_path):
    path = tmp_path / "bad.jsonl"
    path.write_text('[]\n', encoding="utf-8")
    with pytest.raises(ValueError, match="line 1"):
        load_records(path)
    path.write_text('{"record_id":\n', encoding="utf-8")
    with pytest.raises(ValueError, match="line 1"):
        load_records(path)


def test_jsonl_rejects_duplicate_ids(tmp_path):
    path = tmp_path / "duplicates.jsonl"
    row = json.dumps({"record_id": "J-001", "provenance": "measured"})
    path.write_text(row + "\n" + row + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate record_id"):
        load_records(path)


def test_audit_chain_appends_and_verifies_checkpoint(tmp_path):
    path = tmp_path / "audit.jsonl"
    chain = AuditChain(str(path))
    head = chain.append({"record_id": "J-001"})
    assert chain.verify() == (True, "1 entries verified")
    assert chain.verify_checkpoint(head) == (True, "checkpoint matches current head")
    assert not chain.verify_checkpoint("0" * 64)[0]
    loaded = AuditChain(str(path))
    assert loaded.verify()[0]
    assert loaded.head_hash == head


def test_tampered_audit_log_is_rejected(tmp_path):
    path = tmp_path / "audit.jsonl"
    chain = AuditChain(str(path))
    chain.append({"record_id": "J-001"})
    entry = json.loads(path.read_text(encoding="utf-8"))
    entry["payload"]["record_id"] = "J-TAMPERED"
    path.write_text(json.dumps(entry) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="verification failed"):
        AuditChain(str(path))


def test_fresh_cli_creates_new_chain_and_checkpoint(tmp_path, capsys):
    source = tmp_path / "sample.jsonl"
    source.write_text(
        '{"record_id":"J-001","provenance":"measured"}\n'
        '{"record_id":"J-002","provenance":"calculated","parent_ids":["J-001"]}\n',
        encoding="utf-8",
    )
    audit = tmp_path / "out_audit.jsonl"
    audit.write_text('stale contents\n', encoding="utf-8")
    checkpoint = tmp_path / "out_checkpoint.txt"
    code = main([
        str(source), "--audit-log", str(audit), "--checkpoint-out", str(checkpoint), "--fresh"
    ])
    output = capsys.readouterr().out
    assert code == 0
    assert "Records evaluated: 2" in output
    assert "Audit chain valid: True" in output
    assert len(audit.read_text(encoding="utf-8").splitlines()) == 2
    assert checkpoint.read_text(encoding="utf-8").strip() == AuditChain(str(audit)).head_hash


def test_fresh_validation_error_does_not_delete_existing_audit(tmp_path, capsys):
    source = tmp_path / "bad.jsonl"
    source.write_text('{"record_id":\n', encoding="utf-8")
    audit = tmp_path / "existing.jsonl"
    audit.write_text("preserve me\n", encoding="utf-8")
    code = main([str(source), "--audit-log", str(audit), "--fresh"])
    assert code == 2
    assert audit.read_text(encoding="utf-8") == "preserve me\n"
    assert "Error:" in capsys.readouterr().err


def test_fresh_and_checkpoint_verification_are_mutually_exclusive(tmp_path, capsys):
    source = tmp_path / "sample.jsonl"
    source.write_text('{"record_id":"J-001","provenance":"measured"}\n', encoding="utf-8")
    code = main([str(source), "--fresh", "--verify-checkpoint", "abc"])
    assert code == 2
    assert "--fresh cannot be combined" in capsys.readouterr().err


def test_empty_batch_does_not_write_stale_checkpoint(tmp_path, capsys):
    source = tmp_path / "empty.jsonl"
    source.write_text("\n", encoding="utf-8")
    checkpoint = tmp_path / "checkpoint.txt"
    checkpoint.write_text("stale-hash\n", encoding="utf-8")
    code = main([str(source), "--audit-log", str(tmp_path / "audit.jsonl"),
                 "--checkpoint-out", str(checkpoint), "--fresh"])
    assert code == 0
    assert checkpoint.read_text(encoding="utf-8") == "stale-hash\n"
    assert "Records evaluated: 0" in capsys.readouterr().out
