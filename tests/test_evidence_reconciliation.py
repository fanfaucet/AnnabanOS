import unittest

from annabanos.evidence_reconciliation import EvidenceState, Observation, reconcile_observations


EVALUATION_TIME = "2026-10-13T12:00:00Z"


def observation(
    observation_id: str,
    *,
    source_id: str = "source-a",
    independence_group: str = "org-a",
    value="ready",
    observed_at: str = "2026-10-13T11:30:00Z",
    ingested_at: str = "2026-10-13T11:31:00Z",
    subject: str = "shipment-17",
    fact_key: str = "status",
    jurisdiction_id: str = "test-jurisdiction",
    visibility: str = "simulation_only",
) -> Observation:
    return Observation(
        observation_id=observation_id,
        source_id=source_id,
        independence_group=independence_group,
        subject=subject,
        fact_key=fact_key,
        value=value,
        observed_at=observed_at,
        ingested_at=ingested_at,
        jurisdiction_id=jurisdiction_id,
        visibility=visibility,
    )


class EvidenceReconciliationTests(unittest.TestCase):
    def test_conflicting_values_are_retained_and_disputed(self):
        result = reconcile_observations(
            [
                observation("obs-1", source_id="carrier", independence_group="carrier", value="ready"),
                observation("obs-2", source_id="warehouse", independence_group="warehouse", value="held"),
            ],
            evaluation_time=EVALUATION_TIME,
        )
        self.assertEqual(len(result["observations"]), 2)
        self.assertEqual(len(result["conflicts"]), 1)
        self.assertEqual(
            {row["evidence_state"] for row in result["observations"]},
            {EvidenceState.DISPUTED.value},
        )
        self.assertEqual(result["conflicts"][0]["observation_ids"], ["obs-1", "obs-2"])

    def test_distinct_declared_groups_are_marked_corroborated(self):
        result = reconcile_observations(
            [
                observation("obs-1", source_id="feed-a", independence_group="org-a"),
                observation("obs-2", source_id="feed-b", independence_group="org-b"),
            ],
            evaluation_time=EVALUATION_TIME,
        )
        self.assertEqual(
            {row["evidence_state"] for row in result["observations"]},
            {EvidenceState.CORROBORATED.value},
        )

    def test_same_declared_group_is_not_corroboration(self):
        result = reconcile_observations(
            [
                observation("obs-1", source_id="feed-a", independence_group="org-a"),
                observation("obs-2", source_id="feed-b", independence_group="org-a"),
            ],
            evaluation_time=EVALUATION_TIME,
        )
        self.assertEqual(
            {row["evidence_state"] for row in result["observations"]},
            {EvidenceState.OBSERVED.value},
        )

    def test_stale_observation_is_flagged_without_claiming_falsehood(self):
        result = reconcile_observations(
            [observation("obs-old", observed_at="2026-10-10T11:00:00Z", ingested_at="2026-10-10T11:01:00Z")],
            evaluation_time=EVALUATION_TIME,
            stale_after_seconds=3600,
        )
        row = result["observations"][0]
        self.assertIn("stale_observation", row["quality_flags"])
        self.assertEqual(row["evidence_state"], EvidenceState.OBSERVED.value)

    def test_missing_provenance_is_unverified(self):
        result = reconcile_observations(
            [observation("obs-1", source_id="")],
            evaluation_time=EVALUATION_TIME,
        )
        row = result["observations"][0]
        self.assertEqual(row["evidence_state"], EvidenceState.UNVERIFIED.value)
        self.assertIn("missing_or_invalid_source_id", row["quality_flags"])

    def test_naive_timestamp_is_unverified(self):
        result = reconcile_observations(
            [observation("obs-1", observed_at="2026-10-13T11:30:00")],
            evaluation_time=EVALUATION_TIME,
        )
        self.assertEqual(result["observations"][0]["evidence_state"], EvidenceState.UNVERIFIED.value)

    def test_fixed_input_and_evaluation_time_are_reproducible(self):
        data = [
            observation("obs-2", source_id="b", independence_group="org-b"),
            observation("obs-1", source_id="a", independence_group="org-a"),
        ]
        first = reconcile_observations(data, evaluation_time=EVALUATION_TIME)
        second = reconcile_observations(reversed(data), evaluation_time=EVALUATION_TIME)
        self.assertEqual(first, second)
        self.assertEqual(first["input_digest_sha256"], second["input_digest_sha256"])

    def test_duplicate_ids_are_all_unverified_independent_of_input_order(self):
        data = [
            observation("same-id", source_id="feed-a"),
            observation("same-id", source_id="feed-b"),
        ]
        first = reconcile_observations(data, evaluation_time=EVALUATION_TIME)
        second = reconcile_observations(reversed(data), evaluation_time=EVALUATION_TIME)
        self.assertEqual(first, second)
        self.assertEqual(
            {row["evidence_state"] for row in first["observations"]},
            {EvidenceState.UNVERIFIED.value},
        )
        self.assertTrue(all("duplicate_observation_id" in row["quality_flags"] for row in first["observations"]))

    def test_non_json_value_is_flagged_without_breaking_review_package(self):
        result = reconcile_observations(
            [observation("obs-bad", value=object())],
            evaluation_time=EVALUATION_TIME,
        )
        row = result["observations"][0]
        self.assertEqual(row["evidence_state"], EvidenceState.UNVERIFIED.value)
        self.assertIn("value_not_json_serializable", row["quality_flags"])
        self.assertIn("input_digest_sha256", result)

    def test_package_is_advisory_and_has_no_external_mutation_authority(self):
        result = reconcile_observations(
            [observation("obs-1")],
            evaluation_time=EVALUATION_TIME,
        )
        self.assertTrue(result["advisory_only"])
        self.assertFalse(result["external_mutation_authorized"])


if __name__ == "__main__":
    unittest.main()
