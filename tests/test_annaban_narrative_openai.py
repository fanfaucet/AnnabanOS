import json
from pathlib import Path

import annaban_narrative_openai as mod


class FakeResponse:
    id = "resp_sim_openai_001"
    output_text = (
        "This is a fictional scene. The dialogue and events are invented.\n\n"
        "A song began playing over the speaker. Jordan paused, glanced up, "
        "then returned to the conversation."
    )


class FakeResponses:
    def __init__(self):
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return FakeResponse()


class FakeClient:
    def __init__(self):
        self.responses = FakeResponses()


def test_dry_run_builds_payload_without_client(tmp_path):
    config = {**mod.DEFAULT_CONFIG, "model": "test-model"}
    audit = tmp_path / "audit.jsonl"
    result = mod.generate_scene(
        "Write a fictional interruption scene.",
        config=config,
        audit_path=audit,
        dry_run=True,
    )
    assert result["execution_record"]["request_sent"] is False
    assert result["execution_record"]["external_effect"] == 0
    assert result["execution_record"]["result"] == "DRY_RUN_PAYLOAD_BUILT"
    assert result["payload"]["model"] == "test-model"
    record = json.loads(audit.read_text(encoding="utf-8").splitlines()[0])
    assert record["request_sent"] is False


def test_mocked_openai_response_is_audited(tmp_path):
    config = {**mod.DEFAULT_CONFIG, "model": "test-model"}
    audit = tmp_path / "audit.jsonl"
    client = FakeClient()
    result = mod.generate_scene(
        "Write a fictional interruption scene.",
        config=config,
        audit_path=audit,
        client=client,
    )
    record = result["execution_record"]
    assert result["scene"].startswith("This is a fictional scene.")
    assert record["request_sent"] is True
    assert record["external_effect"] == 1
    assert record["provider_response_verified"] is True
    assert record["response_id"] == "resp_sim_openai_001"
    assert client.responses.calls[0]["model"] == "test-model"
    assert json.loads(audit.read_text(encoding="utf-8").splitlines()[0])["result"] == "RESPONSE_RECEIVED"


def test_verifier_flags_internal_state_language():
    result = mod.verify_scene(
        "Maya felt nervous and secretly wanted Jon to stay."
    )
    assert result["review_status"] == "HUMAN_REVIEW_RECOMMENDED"
    assert len(result["review_flags"]) >= 2
    assert result["disclaimer_detected"] is False
