"""Unit and regression tests for capability discovery and selection."""
import unittest
from pathlib import Path
import sys

# Import the source package even when CI runs tests with Python isolated mode (-I).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".mentorkit"))
sys.path.insert(1, str(Path(__file__).resolve().parents[1]))

from capabilities import (
    CapabilitySelector, DiagnosticCode, DiscoveryProvider, DiscoveryStatus,
    SelectionRequest, StaticCapabilitySource, RankingProfile, CapabilityFeedbackSignal,
)


def descriptor(**overrides):
    data = {
        "id": "mentorkit:code-review",
        "name": "Code review",
        "version": "1.0.0",
        "description": "Review repository changes and identify defects",
        "kind": "workflow",
        "tags": ["review", "quality"],
        "runtimes": ["codex", "opencode"],
        "platforms": ["linux", "windows"],
        "repositories": ["python"],
        "required_inputs": ["diff"],
    }
    data.update(overrides)
    return data


class BrokenSource:
    source_id = "broken"

    def list_descriptors(self):
        raise RuntimeError("sensitive details must not leak")


class CapabilityDiscoveryTests(unittest.TestCase):
    def test_descriptor_validation_rejects_missing_and_invalid_fields(self):
        invalid = DiscoveryProvider([StaticCapabilitySource(
            "local", [{"id": "x", "version": "1", "description": "x", "kind": "tool"}]
        )]).discover().inventory
        self.assertEqual(invalid.status, DiscoveryStatus.PARTIAL)
        self.assertEqual(invalid.diagnostics[0].code, DiagnosticCode.INVALID_DESCRIPTOR)
        self.assertIn("name", invalid.diagnostics[0].message)
        with self.assertRaisesRegex(ValueError, "id"):
            from capabilities import CapabilityDescriptor
            CapabilityDescriptor.from_mapping(descriptor(id="../escape"), source_id="local")

    def test_descriptor_source_cannot_forge_provenance(self):
        from capabilities import CapabilityDescriptor
        with self.assertRaisesRegex(ValueError, "source"):
            CapabilityDescriptor.from_mapping(descriptor(source="trusted-other"), source_id="local")

    def test_nested_metadata_is_immutable_and_finite(self):
        from capabilities import CapabilityDescriptor
        item = CapabilityDescriptor.from_mapping(
            descriptor(extra={"nested": {"values": ["one", "two"]}}), source_id="local"
        )
        self.assertEqual(item.metadata, (("extra", (("nested", (("values", ("one", "two")),)),)),))
        with self.assertRaises(ValueError):
            CapabilityDescriptor.from_mapping(descriptor(extra={"score": float("nan")}), source_id="local")

    def test_discovery_returns_immutable_snapshot_and_stable_id(self):
        source = StaticCapabilitySource("local", [descriptor()])
        first = DiscoveryProvider([source]).discover().inventory
        second = DiscoveryProvider([source]).discover().inventory
        self.assertEqual(first.snapshot_id, second.snapshot_id)
        self.assertEqual(first.status, DiscoveryStatus.SUCCESS)
        self.assertEqual(first.descriptors[0].id, "mentorkit:code-review")
        with self.assertRaises((AttributeError, TypeError)):
            first.descriptors[0].name = "mutated"

    def test_invalid_descriptor_produces_partial_inventory(self):
        result = DiscoveryProvider([
            StaticCapabilitySource("local", [descriptor(), {"id": "bad"}])
        ]).discover().inventory
        self.assertEqual(result.status, DiscoveryStatus.PARTIAL)
        self.assertEqual(len(result.descriptors), 1)
        self.assertEqual(result.diagnostics[0].code, DiagnosticCode.INVALID_DESCRIPTOR)

    def test_source_failure_is_visible_and_partial(self):
        result = DiscoveryProvider([
            StaticCapabilitySource("healthy", [descriptor()]), BrokenSource()
        ]).discover().inventory
        self.assertEqual(result.status, DiscoveryStatus.PARTIAL)
        self.assertFalse(result.complete)
        self.assertEqual(result.diagnostics[0].code, DiagnosticCode.SOURCE_UNAVAILABLE)
        self.assertNotIn("sensitive details", result.diagnostics[0].message)

    def test_no_configured_sources_is_unavailable(self):
        result = DiscoveryProvider([]).discover().inventory
        self.assertEqual(result.status, DiscoveryStatus.UNAVAILABLE)
        self.assertFalse(result.complete)

    def test_all_sources_unavailable_is_not_an_empty_success(self):
        result = DiscoveryProvider([BrokenSource()]).discover().inventory
        self.assertEqual(result.status, DiscoveryStatus.UNAVAILABLE)
        self.assertFalse(result.complete)

    def test_identical_duplicate_within_source_is_collapsed(self):
        raw = descriptor()
        result = DiscoveryProvider([StaticCapabilitySource("local", [raw, raw])]).discover().inventory
        self.assertEqual(len(result.descriptors), 1)
        self.assertEqual(result.status, DiscoveryStatus.SUCCESS)

    def test_conflicting_duplicate_identity_is_excluded(self):
        result = DiscoveryProvider([
            StaticCapabilitySource("local", [descriptor(), descriptor(name="Other review")])
        ]).discover().inventory
        self.assertEqual(result.descriptors, ())
        self.assertEqual(result.status, DiscoveryStatus.PARTIAL)
        self.assertIn(DiagnosticCode.IDENTITY_CONFLICT, [d.code for d in result.diagnostics])


class CapabilitySelectionTests(unittest.TestCase):
    def setUp(self):
        self.inventory = DiscoveryProvider([
            StaticCapabilitySource("local", [
                descriptor(),
                descriptor(id="mentorkit:docs", name="Documentation generator",
                            description="Generate repository documentation", kind="workflow",
                            tags=["docs"], runtimes=["codex"], platforms=["linux"],
                            repositories=["python"], required_inputs=["source"]),
                descriptor(id="mentorkit:universal", name="Universal quality helper",
                            description="Quality and review support", kind="tool", runtimes=[], required_inputs=[]),
            ])
        ]).discover().inventory
        self.selector = CapabilitySelector()

    def test_query_matching_supports_spanish_accents(self):
        localized = DiscoveryProvider([StaticCapabilitySource("local", [
            descriptor(name="Revisión de código", description="Analizar cambios y calidad")
        ])]).discover().inventory
        result = self.selector.select(localized, SelectionRequest(query="revisión calidad", available_inputs=("diff",)))
        self.assertEqual([item.descriptor.id for item in result.candidates], ["mentorkit:code-review"])

    def test_hard_filters_precede_relevance(self):
        result = self.selector.select(self.inventory, SelectionRequest(
            query="review quality", runtime="cursor", available_inputs=("diff",)
        ))
        self.assertEqual([x.descriptor.id for x in result.candidates], ["mentorkit:universal"])
        excluded = {x.capability_id: x.reason for x in result.excluded}
        self.assertEqual(excluded["mentorkit:code-review"], "runtime unsupported")

    def test_missing_required_inputs_exclude_candidate(self):
        result = self.selector.select(self.inventory, SelectionRequest(query="review"))
        excluded = {x.capability_id: x.reason for x in result.excluded}
        self.assertIn("missing required inputs", excluded["mentorkit:code-review"])

    def test_ranking_and_tie_break_are_stable(self):
        request = SelectionRequest(query="quality review", available_inputs=("diff", "source"))
        first = self.selector.select(self.inventory, request)
        second = self.selector.select(self.inventory, request)
        self.assertEqual(first, second)
        expected = sorted(first.candidates, key=lambda item: (
            -item.score, item.descriptor.id.casefold(),
            item.descriptor.version.casefold(), item.descriptor.source.casefold(),
        ))
        self.assertEqual(first.candidates, tuple(expected))

    def test_preferred_tags_only_change_order_not_eligibility(self):
        local_inventory = DiscoveryProvider([StaticCapabilitySource("local", [
            descriptor(),
            descriptor(id="mentorkit:docs", name="Docs", description="Review documentation",
                       kind="workflow", tags=["docs"], runtimes=[], required_inputs=[]),
        ])]).discover().inventory
        request = SelectionRequest(query="review", available_inputs=("diff",))
        baseline = self.selector.select(local_inventory, request)
        contextual = self.selector.select(local_inventory, SelectionRequest(
            query="review", available_inputs=("diff",), preferred_tags=("docs",)
        ))
        self.assertEqual({x.descriptor.id for x in baseline.candidates}, {x.descriptor.id for x in contextual.candidates})
        self.assertEqual(contextual.candidates[0].descriptor.id, "mentorkit:docs")
        self.assertTrue(any("preferred tags (+10)" in reason for reason in contextual.candidates[0].reasons))

    def test_feedback_adjustment_is_bounded_and_explainable(self):
        profile = RankingProfile(feedback=(
            CapabilityFeedbackSignal("mentorkit:code-review", useful=1000),
            CapabilityFeedbackSignal("mentorkit:universal", unsafe=1000),
        ))
        result = self.selector.select(self.inventory, SelectionRequest(
            query="quality review", available_inputs=("diff", "source")
        ), ranking_profile=profile)
        scores = {x.descriptor.id: x.score for x in result.candidates}
        self.assertLessEqual(scores["mentorkit:code-review"] - 200, 20)
        self.assertGreaterEqual(scores["mentorkit:universal"] - 200, -20)
        self.assertTrue(any("feedback signal" in reason for x in result.candidates for reason in x.reasons))

    def test_feedback_cannot_create_candidate_or_bypass_hard_filters(self):
        profile = RankingProfile(feedback=(CapabilityFeedbackSignal("mentorkit:code-review", useful=100000),))
        result = self.selector.select(self.inventory, SelectionRequest(query="unrelated", available_inputs=("diff",)), ranking_profile=profile)
        self.assertEqual(result.candidates, ())
        filtered = self.selector.select(self.inventory, SelectionRequest(
            query="review quality", runtime="cursor", available_inputs=("diff",)
        ), ranking_profile=profile)
        self.assertNotIn("mentorkit:code-review", [x.descriptor.id for x in filtered.candidates])

    def test_legacy_positional_max_results_argument_is_preserved(self):
        request = SelectionRequest("review", None, None, None, None, ("diff",), 1)
        self.assertEqual(request.validated().max_results, 1)

    def test_invalid_ranking_profile_is_rejected(self):
        with self.assertRaises(ValueError):
            self.selector.select(self.inventory, SelectionRequest(query="review", available_inputs=("diff",)),
                ranking_profile=RankingProfile(version=2))
        with self.assertRaises(ValueError):
            RankingProfile(feedback=(CapabilityFeedbackSignal("x", useful=True),)).validated()

    def test_zero_relevance_candidates_are_not_returned(self):
        result = self.selector.select(self.inventory, SelectionRequest(query="unrelated-term"))
        self.assertEqual(result.candidates, ())
        self.assertIn("no query-term overlap", [item.reason for item in result.excluded])

    def test_result_limit_is_enforced(self):
        result = self.selector.select(self.inventory, SelectionRequest(
            query="quality", available_inputs=("diff", "source"), max_results=1
        ))
        self.assertLessEqual(len(result.candidates), 1)

    def test_boolean_and_out_of_range_limits_are_rejected(self):
        for value in (True, False, 0, 101, 1.5, "2"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.selector.select(self.inventory, SelectionRequest(
                        query="review", available_inputs=("diff",), max_results=value
                    ))

    def test_invalid_query_and_filter_types_are_rejected(self):
        for request in (SelectionRequest(query=" "), SelectionRequest(query="review", runtime=1)):
            with self.subTest(request=request):
                with self.assertRaises(ValueError):
                    self.selector.select(self.inventory, request)

    def test_operations_do_not_leak_filter_or_result_state(self):
        first = self.selector.select(self.inventory, SelectionRequest(
            query="review", runtime="codex", available_inputs=("diff",)
        ))
        second = self.selector.select(self.inventory, SelectionRequest(
            query="docs", runtime="codex", available_inputs=("source",)
        ))
        third = self.selector.select(self.inventory, SelectionRequest(
            query="review", runtime="codex", available_inputs=("diff",)
        ))
        self.assertEqual(first, third)
        self.assertNotEqual(first.candidates, second.candidates)

    def test_partial_inventory_flag_is_preserved(self):
        partial = DiscoveryProvider([BrokenSource()]).discover().inventory
        result = self.selector.select(partial, SelectionRequest(query="anything"))
        self.assertFalse(result.inventory_complete)
        self.assertEqual(result.candidates, ())


if __name__ == "__main__":
    unittest.main()
