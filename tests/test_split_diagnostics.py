"""Measured split objectives, bounded effort and unchanged published semantics."""

import hashlib
import itertools
import json
from collections import Counter
from copy import deepcopy
from fractions import Fraction

import pytest

from image_dataset_train import splitting
from image_dataset_train.config import ExportConfig
from image_dataset_train.splitting import assign_splits, plan_splits, verify_split_diagnostics


def _legacy_fixture():
    definitions = [
        ("a", 3, {"labels": ["portrait", "blue"], "subset": "solo"}),
        ("b", 2, {"labels": ["landscape"], "subset": "scenery"}),
        ("c", 1, {"labels": ["blue"], "subset": "solo"}),
        ("d", 4, {"labels": ["ignored"], "labels_reviewed": False, "subset_reviewed": False}),
        ("e", 2, {"labels": [], "subset": None}),
        ("f", 2, {"labels": ["portrait"], "subset": "日本語"}),
    ]
    return [(key, deepcopy(member)) for key, count, member in definitions for _ in range(count)]


# Captured from the preserved qualified 0.31.0 implementation, before CF11.
LEGACY_DIGESTS = {
    "0:size:0": "502a8b8f00c7f7299eed992ef3344b7c70b4505b3f8c8380b152f380c6d4b8b7",
    "0:size:0.2": "f0420ff78ff6df2aa22cc9ee4f9aa43be2ba041660608fd08090f935435e7f4c",
    "0:size:0.5": "42aa1d56e7f27d447658c767bde2dcd2b2a86980f51fad6bea5e171ef69dec59",
    "0:semantic:0": "6b8a7059ee268a19226352b7ef1687d616fa314eddfdaa09e303151b90b899e3",
    "0:semantic:0.2": "f8ce73efa0940baf5ada63076da8c5fe7ecc9205e5110a6b19e9b90e82350615",
    "0:semantic:0.5": "3c2333c8a86b2a86f07c4a345dbce66e3b60887c98df02124200a1f931a82072",
    "17:size:0": "203b9a216ae953fbf3620934aee673c4b6bcc7e73f78894f95611ed6ff85c5a6",
    "17:size:0.2": "a020bcc70b45ad2af97ea110e4593ce3753e29ef003763aef6533d2d03f9bc0d",
    "17:size:0.5": "41fc672501e93e7c54ee3d8b057e47fc0b55a1cc040ea1735779f3bcc92c8d0c",
    "17:semantic:0": "e6d5e5f984eed08f23f77ed5055acff7964fd7cda37b46534d63fdd4a269a45e",
    "17:semantic:0.2": "41ebe49f6428a5710b9ab47ac2e914d09bd4b17233c82bddedc953788e5c75f0",
    "17:semantic:0.5": "babcd45b94d4ca21ffc1291fa6413357eef65feed9b42584fda9bf720690308a",
    "20261011:size:0": "7416cd11df7aec350c406e7579a3b1f4e785838a441db343c71c22ca9f05e2a7",
    "20261011:size:0.2": "caecd84064114a40b08e2a9465da0ce8ad293c1d1eacdded002f4bc83e0c6075",
    "20261011:size:0.5": "38654c8805481e266c053fee2fbdedc5e37ecdf061ba10320468d3637e230356",
    "20261011:semantic:0": "5a45bd9cb90d8270827b48edc59e2c1b90bda580055192b7f164ea55f94aa23d",
    "20261011:semantic:0.2": "d0690539ccbe418e4caf6f2bf34a83aed71a59cf21acc6eb8ac56dc9a93d3ff2",
    "20261011:semantic:0.5": "4012e294fb690cb4cdc41f462980f16e5445ded39bd76147a8167dc8533cc90d",
}


@pytest.mark.parametrize("seed", [0, 17, 20261011])
@pytest.mark.parametrize("strategy", ["size", "semantic"])
@pytest.mark.parametrize("ratio", [0, 0.2, 0.5])
def test_legacy_plan_projection_keeps_all_fields_and_assignments(seed, strategy, ratio):
    included = _legacy_fixture()
    settings = ExportConfig(seed=seed, split_strategy=strategy, validation_ratio=ratio)
    result = plan_splits(included, settings)
    assert result == plan_splits(list(reversed(included)), settings)
    verify_split_diagnostics(included, result)
    legacy = {key: value for key, value in result.items() if key != "diagnostics"}
    encoded = json.dumps(legacy, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(encoded).hexdigest() == LEGACY_DIGESTS[f"{seed}:{strategy}:{ratio}"]


def _segregated(groups):
    settings = ExportConfig(validation_ratio=0.5)
    initial = assign_splits({f"group-{index}": 1 for index in range(groups)}, settings)
    included = [
        (
            key,
            {
                "labels": ["red" if split == "validation" else "blue"],
                "subset": "warm" if split == "validation" else "cold",
            },
        )
        for key, split in initial.items()
    ]
    return included, settings


def _independent_objective(included, assignments, ratio):
    """Finite rational calculation, independent of the implementation helpers."""
    ratio = Fraction(str(ratio))
    validation_images = sum(assignments[group] == "validation" for group, _ in included)
    total, valid = Counter(), Counter()
    for group, member in included:
        labels = (
            member.get("labels", []) if member.get("labels_reviewed", "labels" in member) else []
        )
        features = [("label", label) for label in labels]
        if member.get("subset_reviewed", "subset" in member) and member.get("subset") is not None:
            features.append(("subset", member["subset"]))
        for feature in features:
            total[feature] += 1
            valid[feature] += assignments[group] == "validation"
    families = Counter(kind for kind, _ in total)
    secondary = sum(
        ((Fraction(valid[key], count) - ratio) ** 2) / families[key[0]]
        for key, count in total.items()
    )
    return abs(validation_images - len(included) * ratio), secondary


def test_tiny_objective_and_pass_counters_match_independent_finite_oracle():
    included, settings = _segregated(4)
    result = plan_splits(included, settings)
    diagnostics = result["diagnostics"]
    assert diagnostics["start"]["image_count_error"] == 0
    assert diagnostics["start"]["family_category_errors"] == {"label": 0.25, "subset": 0.25}
    assert diagnostics["start"]["category_error"] == 0.5
    assert diagnostics["end"]["category_error"] == 0
    assert diagnostics["objective"]["delta_round_digits"] == 12
    search = diagnostics["search"]
    assert (search["accepted_moves"], search["accepted_swaps"], search["passes_evaluated"]) == (
        0,
        1,
        2,
    )
    assert search["move_scores_evaluated"] == search["legal_moves_evaluated"] == 8
    assert search["swap_pairs_evaluated"] == 5
    assert search["last_pass"]["swap_pairs_evaluated"] == 4
    assert search["last_pass"]["accepted"] is None
    assert search["termination"] == "no_improving_candidate"
    groups = [key for key, _ in included]
    oracle = min(
        _independent_objective(
            included, {key: "validation" if key in chosen else "train" for key in groups}, 0.5
        )
        for size in range(1, len(groups))
        for chosen in itertools.combinations(groups, size)
    )
    assert _independent_objective(included, result["assignments"], 0.5) == oracle == (0, 0)
    verify_split_diagnostics(included, result)


def test_fixed_pass_budget_records_no_unperformed_final_optimality_check():
    included, settings = _segregated(128)
    result = plan_splits(included, settings)
    search = result["diagnostics"]["search"]
    assert search["passes_evaluated"] == result["optimization_passes"] == 32
    assert search["accepted_swaps"] == 32 and search["accepted_moves"] == 0
    assert search["termination"] == "pass_limit_reached"
    assert search["limits_reached"] == ["pass_budget"]
    assert search["last_pass"]["accepted"] == "swap"
    assert result["diagnostics"]["end"]["category_error"] == 0
    assert result["search_limit_reached"] is True
    verify_split_diagnostics(included, result)


def test_unique_signature_shortlist_budget_is_distinct_from_pass_budget():
    included = [(f"g-{index}", {"labels": [f"unique-{index}"]}) for index in range(140)]
    result = plan_splits(included, ExportConfig(validation_ratio=0.5))
    search = result["diagnostics"]["search"]
    assert search["termination"] == "no_improving_candidate"
    assert search["passes_evaluated"] == search["shortlist_limited_passes"] == 1
    assert search["last_pass"]["removal_signatures"] == 70
    assert search["last_pass"]["addition_signatures"] == 70
    assert (
        search["last_pass"]["removal_shortlist"] == search["last_pass"]["addition_shortlist"] == 64
    )
    assert search["swap_pairs_evaluated"] == 4096
    assert search["limits_reached"] == ["swap_shortlist_budget"]
    assert result["search_limit_reached"] is False
    verify_split_diagnostics(included, result)


@pytest.mark.parametrize(
    "included,settings,reasons",
    [
        (
            [],
            ExportConfig(validation_ratio=0),
            ["no_reviewed_strata", "zero_validation_ratio", "fewer_than_two_groups"],
        ),
        ([("one", {"labels": ["rare"]})], ExportConfig(), ["fewer_than_two_groups"]),
        ([("a", {}), ("b", {})], ExportConfig(), ["no_reviewed_strata"]),
        (
            [("a", {"labels": ["x"]}), ("b", {"labels": ["x"]})],
            ExportConfig(split_strategy="size"),
            ["size_strategy"],
        ),
        (
            [("a", {"labels": ["x"]}), ("b", {"labels": ["x"]})],
            ExportConfig(validation_ratio=0),
            ["zero_validation_ratio"],
        ),
    ],
)
def test_unattempted_semantic_search_has_explicit_reasons_and_zero_work(
    included, settings, reasons
):
    result = plan_splits(included, settings)
    search = result["diagnostics"]["search"]
    assert search["attempted"] is False
    assert search["not_attempted_reasons"] == reasons
    assert search["termination"] == "not_attempted" and search["last_pass"] is None
    assert search["passes_evaluated"] == search["accepted_moves"] == search["accepted_swaps"] == 0
    assert search["move_scores_evaluated"] == search["swap_pairs_evaluated"] == 0
    assert search["budgets"] == {
        "passes": 32,
        "swap_representatives_per_side": 64,
        "swap_pairs_per_pass": 4096,
    }
    verify_split_diagnostics(included, result)


def test_structure_distinguishes_unreviewed_empty_and_single_group_zero_target():
    included = [
        (
            "a",
            {
                "labels": ["ignored"],
                "labels_reviewed": False,
                "subset": "ignored",
                "subset_reviewed": False,
            },
        ),
        ("a", {"labels": [], "subset": None}),
        ("b", {"labels": ["rare"], "subset": "solo"}),
        ("c", {}),
    ]
    result = plan_splits(included, ExportConfig(validation_ratio=0))
    diagnostics = result["diagnostics"]
    structure = diagnostics["structure"]
    assert diagnostics["objective"]["family_strata"] == {"label": 1, "subset": 1}
    assert structure["labels_unreviewed_images"] == structure["subsets_unreviewed_images"] == 2
    assert (
        structure["labels_reviewed_empty_images"]
        == structure["subsets_reviewed_unassigned_images"]
        == 1
    )
    assert structure["images_without_reviewed_features"] == 3
    assert structure["largest_group_images"] == 2
    assert {item["limit"] for item in structure["single_group_strata"]} == {
        "zero_validation_target"
    }
    positive = plan_splits(included, ExportConfig(validation_ratio=0.2))["diagnostics"]["structure"]
    assert {item["limit"] for item in positive["single_group_strata"]} == {
        "indivisible_single_group"
    }
    assert positive["noninteger_validation_target"] is True
    assert positive["whole_group_target_feasibility"] == "not_evaluated"


def test_optional_verification_does_not_search_or_add_diagnostics_to_old_plans(monkeypatch):
    included, settings = _segregated(4)
    result = plan_splits(included, settings)
    monkeypatch.setattr(
        splitting, "plan_splits", lambda *args: pytest.fail("semantic search repeated")
    )
    verify_split_diagnostics(included, result)
    del result["diagnostics"]
    monkeypatch.setattr(
        splitting, "assign_splits", lambda *args: pytest.fail("legacy plan replay changed")
    )
    before = deepcopy(result)
    verify_split_diagnostics(included, result)
    assert result == before and "diagnostics" not in result


@pytest.mark.parametrize(
    "path,value",
    [
        (("schema_version",), 2),
        (("schema_version",), True),
        (("start", "category_error"), 99),
        (("end", "image_count_error"), False),
        (("objective", "delta_round_digits"), 6),
        (("structure", "groups_indivisible"), False),
        (("search", "budgets", "passes"), 100),
        (("search", "accepted_swaps"), True),
        (("search", "passes_evaluated"), 1),
        (("search", "termination"), "globally_optimal"),
        (("search", "last_pass", "selected_groups"), 0),
    ],
)
def test_recorded_diagnostic_mismatches_are_rejected(path, value):
    included, settings = _segregated(4)
    result = plan_splits(included, settings)
    target = result["diagnostics"]
    for part in path[:-1]:
        target = target[part]
    target[path[-1]] = value
    with pytest.raises(ValueError):
        verify_split_diagnostics(included, result)


@pytest.mark.parametrize(
    "counter", ["legal_moves_evaluated", "swap_pairs_evaluated", "shortlist_limited_passes"]
)
def test_one_pass_cannot_report_more_aggregate_work_than_its_only_pass(counter):
    included = [(key, {"labels": [key]}) for key in ("a", "b", "c")]
    result = plan_splits(included, ExportConfig(validation_ratio=0.2))
    search = result["diagnostics"]["search"]
    assert search["passes_evaluated"] == 1
    search[counter] += 1
    if counter == "shortlist_limited_passes":
        search["limits_reached"] = ["swap_shortlist_budget"]
    with pytest.raises(ValueError):
        verify_split_diagnostics(included, result)


@pytest.mark.parametrize(
    "mutation", ["last_legal_only", "last_swaps_only", "inflated_swaps", "move_parity"]
)
def test_multiple_passes_require_feasible_aggregate_work_and_move_parity(mutation):
    included, settings = _segregated(128)
    result = plan_splits(included, settings)
    search = result["diagnostics"]["search"]
    assert search["passes_evaluated"] == search["accepted_swaps"] == 32
    if mutation == "last_legal_only":
        search["legal_moves_evaluated"] = search["last_pass"]["legal_moves_evaluated"]
    elif mutation == "last_swaps_only":
        search["swap_pairs_evaluated"] = search["last_pass"]["swap_pairs_evaluated"]
    elif mutation == "inflated_swaps":
        search["swap_pairs_evaluated"] = search["passes_evaluated"] * 4096
    else:
        search["accepted_moves"] += 1
        search["accepted_swaps"] -= 1
    with pytest.raises(ValueError):
        verify_split_diagnostics(included, result)


@pytest.mark.parametrize("mutation", ["legal_move", "extra_swap", "invented_limit"])
def test_two_group_search_preserves_exact_work_bounds_across_passes(mutation):
    included = [("a", {"labels": ["shared", "rare"]}), ("b", {"labels": ["shared"]})]
    result = plan_splits(included, ExportConfig(seed=0, validation_ratio=0.2))
    search = result["diagnostics"]["search"]
    assert search["passes_evaluated"] == 2 and search["accepted_swaps"] == 1
    assert search["legal_moves_evaluated"] == 0 and search["swap_pairs_evaluated"] == 2
    if mutation == "legal_move":
        search["legal_moves_evaluated"] = 1
    elif mutation == "extra_swap":
        search["swap_pairs_evaluated"] += 1
    else:
        search["shortlist_limited_passes"] = 1
        search["limits_reached"] = ["swap_shortlist_budget"]
    with pytest.raises(ValueError):
        verify_split_diagnostics(included, result)


def test_terminal_signature_counts_match_the_unchanged_saved_assignment():
    included, settings = _segregated(4)
    result = plan_splits(included, settings)
    search = result["diagnostics"]["search"]
    assert search["last_pass"]["removal_signatures"] == 2
    search["last_pass"].update(removal_signatures=1, removal_shortlist=1, swap_pairs_evaluated=2)
    search["swap_pairs_evaluated"] = 3
    with pytest.raises(ValueError, match="signature counts"):
        verify_split_diagnostics(included, result)


def test_each_earlier_limited_pass_requires_at_least_64_swap_pairs():
    included, settings = _segregated(140)
    for group, member in included:
        member["labels"].append("unique-" + group)
    result = plan_splits(included, settings)
    verify_split_diagnostics(included, result)
    search = result["diagnostics"]["search"]
    assert search["passes_evaluated"] == search["shortlist_limited_passes"] == 32
    search["swap_pairs_evaluated"] = (
        search["last_pass"]["swap_pairs_evaluated"] + search["passes_evaluated"] - 1
    )
    with pytest.raises(ValueError, match="totals"):
        verify_split_diagnostics(included, result)


@pytest.mark.parametrize("remaining_partition", ["train", "validation"])
def test_attempted_search_cannot_empty_either_partition(remaining_partition):
    included, settings = _segregated(4)
    result = plan_splits(included, settings)
    sizes = Counter(group for group, _ in included)
    initial = assign_splits(dict(sizes), settings)
    result["assignments"] = {group: remaining_partition for group in sizes}
    # Isolate accounting from objective reconciliation: neither a move nor a swap
    # can remove the last group from either partition during an attempted search.
    with pytest.raises(ValueError, match="nonempty train and validation"):
        splitting._verify_search_accounting(
            result["diagnostics"]["search"], result, sizes, {}, initial
        )


def test_last_move_starting_count_must_be_reachable_by_the_prior_moves():
    included, settings = _segregated(128)
    result = plan_splits(included, settings)
    sizes = Counter(group for group, _ in included)
    initial = assign_splits(dict(sizes), settings)
    search = result["diagnostics"]["search"]
    added = next(group for group, split in result["assignments"].items() if split == "train")
    result["assignments"][added] = "validation"
    search.update(accepted_moves=1, accepted_swaps=31)
    search["last_pass"].update(selected_groups=66, accepted="move")
    # The final count 65 is one move from the initial 64, but the alleged
    # pre-move count 66 cannot be reached by the 31 earlier swaps.
    with pytest.raises(ValueError, match="Final split search pass"):
        splitting._verify_search_accounting(search, result, sizes, {}, initial)


def test_distinct_signatures_require_swap_work_in_every_prior_pass():
    included, settings = _segregated(4)
    for group, member in included:
        member["labels"].append("unique-" + group)
    result = plan_splits(included, settings)
    verify_split_diagnostics(included, result)
    search = result["diagnostics"]["search"]
    assert search["passes_evaluated"] == 2
    assert search["last_pass"]["swap_pairs_evaluated"] == 4
    # Four distinct signatures split across nonempty sides require at least
    # three candidate pairs, even for a one-versus-three partition.
    search["swap_pairs_evaluated"] = search["last_pass"]["swap_pairs_evaluated"] + 1
    with pytest.raises(ValueError, match="totals"):
        verify_split_diagnostics(included, result)


def test_more_than_128_distinct_signatures_require_a_limit_on_every_pass():
    included, settings = _segregated(140)
    for group, member in included:
        member["labels"].append("unique-" + group)
    result = plan_splits(included, settings)
    verify_split_diagnostics(included, result)
    search = result["diagnostics"]["search"]
    assert search["passes_evaluated"] == search["shortlist_limited_passes"] == 32
    search["shortlist_limited_passes"] -= 1
    with pytest.raises(ValueError, match="Every split search pass"):
        verify_split_diagnostics(included, result)
