"""Deterministic group allocation with reviewed multi-label and subset balancing."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass

from image_dataset_train.annotations import annotation_fields, annotation_summary
from image_dataset_train.config import ExportConfig

MAX_SEARCH_PASSES = 32
MAX_SWAP_REPRESENTATIVES = 64
DELTA_ROUND_DIGITS = 12


@dataclass(frozen=True)
class SplitSearchBudget:
    passes: int = MAX_SEARCH_PASSES
    swap_representatives_per_side: int = MAX_SWAP_REPRESENTATIVES

    def __post_init__(self):
        for name, maximum in (
            ("passes", MAX_SEARCH_PASSES),
            ("swap_representatives_per_side", MAX_SWAP_REPRESENTATIVES),
        ):
            value = getattr(self, name)
            if type(value) is not int or not 1 <= value <= maximum:
                raise ValueError(f"Split budget {name} must be an integer in 1..{maximum}")


DEFAULT_SEARCH_BUDGET = SplitSearchBudget()


def split_work_bound(included, settings: ExportConfig, budget: SplitSearchBudget) -> dict:
    """Conservative search delta/feature terms, excluding setup and sorting work."""
    vectors = defaultdict(set)
    for group, member in included:
        vectors[group].update(_features(member))
    features = set().union(*vectors.values()) if vectors else set()
    groups = len(vectors)
    if (
        settings.split_strategy != "semantic"
        or not features
        or not settings.validation_ratio
        or groups < 2
    ):
        return {"candidate_delta_evaluations": 0, "reviewed_feature_terms": 0}
    cap = budget.swap_representatives_per_side
    pairs = min(cap, groups // 2) * min(cap, (groups + 1) // 2)
    return {
        "candidate_delta_evaluations": budget.passes * (groups + pairs),
        "reviewed_feature_terms": budget.passes
        * (
            sum(map(len, vectors.values()))
            + pairs * min(len(features), 2 * max(map(len, vectors.values())))
        ),
    }


def _rank(seed: int, key: str) -> str:
    return hashlib.sha256(json.dumps([seed, key], ensure_ascii=False).encode()).hexdigest()


def assign_splits(groups: dict[str, int], settings: ExportConfig) -> dict[str, str]:
    """The original image-count allocator, also used as the semantic starting point."""
    order = sorted(groups, key=lambda key: (_rank(settings.seed, key), key))
    total = sum(groups.values())
    target = total * settings.validation_ratio
    validation, selected = 0, set()
    if target and len(order) > 1:
        for key in order:
            candidate = validation + groups[key]
            if candidate < total and abs(candidate - target) < abs(validation - target):
                selected.add(key)
                validation = candidate
        if not selected:
            selected.add(min(order, key=lambda key: abs(groups[key] - target)))
    return {key: "validation" if key in selected else "train" for key in sorted(groups)}


def _features(member: dict) -> list[tuple[str, str]]:
    fields = annotation_fields(member)
    result = [("label", label) for label in fields["labels"]] if fields["labels_reviewed"] else []
    if fields["subset_reviewed"] and fields["subset"] is not None:
        result.append(("subset", fields["subset"]))
    return result


def balance_report(
    included: list[tuple[str, dict]], assignments: dict[str, str], ratio: float
) -> dict:
    totals, validation = Counter(), Counter()
    memberships, subsets = defaultdict(set), defaultdict(set)
    for group_id, member in included:
        for feature in _features(member):
            totals[feature] += 1
            validation[feature] += assignments[group_id] == "validation"
            memberships[feature].add(group_id)
            if feature[0] == "subset":
                subsets[group_id].add(feature[1])
    return {
        "annotations": annotation_summary(member for _, member in included),
        "strata": [
            {
                "kind": kind,
                "name": name,
                "images": count,
                "groups": len(memberships[(kind, name)]),
                "target_validation_images": count * ratio,
                "validation_images": validation[(kind, name)],
                "train_images": count - validation[(kind, name)],
                "single_group": len(memberships[(kind, name)]) == 1,
                "missing_validation": validation[(kind, name)] == 0,
                "missing_train": validation[(kind, name)] == count,
            }
            for (kind, name), count in sorted(totals.items())
        ],
        "mixed_subset_groups": {
            key: sorted(values) for key, values in sorted(subsets.items()) if len(values) > 1
        },
    }


def _objective_definition(totals: Counter) -> dict:
    return {
        "priority": ["image_count_error", "category_error"],
        "image_count_error": "absolute_validation_image_count_error",
        "category_error": "sum_of_family_mean_normalized_squared_errors",
        "comparison": "lexicographic_strict_improvement",
        "delta_round_digits": DELTA_ROUND_DIGITS,
        "family_strata": dict(sorted(Counter(kind for kind, _ in totals).items())),
    }


def _objective_values(sizes, vectors, totals, assignments, ratio) -> dict:
    selected = {key for key, split in assignments.items() if split == "validation"}
    validation = sum(sizes[key] for key in selected)
    target = sum(sizes.values()) * ratio
    counts = Counter()
    for key in sorted(selected):
        counts.update(vectors[key])
    families = Counter(kind for kind, _ in totals)
    family_errors = {kind: 0.0 for kind in sorted(families)}
    for key, total in sorted(totals.items()):
        family_errors[key[0]] += (counts[key] - total * ratio) ** 2 / (
            total * total * families[key[0]]
        )
    return {
        "validation_images": validation,
        "target_validation_images": target,
        "image_count_error": abs(validation - target),
        "category_error": sum(family_errors.values()),
        "family_category_errors": family_errors,
    }


def _structure(included, sizes, balance, ratio) -> dict:
    target = len(included) * ratio
    fields = [annotation_fields(member) for _, member in included]
    return {
        "images": len(included),
        "groups": len(sizes),
        "largest_group_images": max(sizes.values(), default=0),
        "groups_indivisible": True,
        "zero_validation_ratio": ratio == 0,
        "zero_validation_target": target == 0,
        "noninteger_validation_target": target != int(target),
        "whole_group_target_feasibility": "not_evaluated",
        "labels_unreviewed_images": sum(not item["labels_reviewed"] for item in fields),
        "subsets_unreviewed_images": sum(not item["subset_reviewed"] for item in fields),
        "labels_reviewed_empty_images": sum(
            bool(item["labels_reviewed"]) and not item["labels"] for item in fields
        ),
        "subsets_reviewed_unassigned_images": sum(
            bool(item["subset_reviewed"]) and item["subset"] is None for item in fields
        ),
        "images_without_reviewed_features": sum(not _features(member) for _, member in included),
        "single_group_strata": [
            {
                **{
                    key: row[key]
                    for key in (
                        "kind",
                        "name",
                        "images",
                        "validation_images",
                        "target_validation_images",
                    )
                },
                "limit": "zero_validation_target" if ratio == 0 else "indivisible_single_group",
            }
            for row in balance["strata"]
            if row["single_group"]
        ],
    }


def _search_diagnostics(settings, sizes, totals, budget=DEFAULT_SEARCH_BUDGET) -> dict:
    reasons = []
    if settings.split_strategy != "semantic":
        reasons.append("size_strategy")
    if not totals:
        reasons.append("no_reviewed_strata")
    if settings.validation_ratio == 0:
        reasons.append("zero_validation_ratio")
    if len(sizes) < 2:
        reasons.append("fewer_than_two_groups")
    return {
        "attempted": not reasons,
        "not_attempted_reasons": reasons,
        "termination": "not_attempted" if reasons else "no_improving_candidate",
        "budgets": {
            "passes": budget.passes,
            "swap_representatives_per_side": budget.swap_representatives_per_side,
            "swap_pairs_per_pass": budget.swap_representatives_per_side**2,
        },
        "passes_evaluated": 0,
        "accepted_moves": 0,
        "accepted_swaps": 0,
        "move_scores_evaluated": 0,
        "legal_moves_evaluated": 0,
        "swap_pairs_evaluated": 0,
        "shortlist_limited_passes": 0,
        "limits_reached": [],
        "last_pass": None,
    }


def plan_splits(
    included: list[tuple[str, dict]],
    settings: ExportConfig,
    *,
    budget: SplitSearchBudget | None = None,
) -> dict:
    budget = budget if budget is not None else SplitSearchBudget()
    if not isinstance(budget, SplitSearchBudget):
        raise ValueError("Split search requires a validated budget")
    shortlist_limit = budget.swap_representatives_per_side
    sizes = Counter(key for key, _ in included)
    assignments = assign_splits(dict(sizes), settings)
    vectors = {key: Counter() for key in sizes}
    for key, member in included:
        vectors[key].update(_features(member))
    totals = Counter()
    for vector in vectors.values():
        totals.update(vector)
    start = _objective_values(sizes, vectors, totals, assignments, settings.validation_ratio)
    search = _search_diagnostics(settings, sizes, totals, budget)
    semantic = settings.split_strategy == "semantic" and bool(totals)
    passes = 0
    capped = False
    if semantic and settings.validation_ratio and len(sizes) > 1:
        ranks = {key: _rank(settings.seed, key) for key in sizes}
        order = sorted(sizes, key=lambda key: (ranks[key], key))
        signatures = {key: (sizes[key], tuple(sorted(vectors[key].items()))) for key in sizes}
        selected = {key for key, split in assignments.items() if split == "validation"}
        counts = Counter()
        for key in order:
            if key in selected:
                counts.update(vectors[key])
        count = sum(sizes[key] for key in selected)
        target = sum(sizes.values()) * settings.validation_ratio
        # Normalize each stratum by its population and average within each family.
        families = Counter(kind for kind, _ in totals)
        weights = {key: 1 / (value * value * families[key[0]]) for key, value in totals.items()}

        def delta(changes):
            return sum(
                (
                    (counts[key] + value - totals[key] * settings.validation_ratio) ** 2
                    - (counts[key] - totals[key] * settings.validation_ratio) ** 2
                )
                * weights[key]
                for key, value in changes.items()
            )

        def improvement(size_delta, changes):
            return round(
                abs(count + size_delta - target) - abs(count - target), DELTA_ROUND_DIGITS
            ), round(delta(changes), DELTA_ROUND_DIGITS)

        # Sparse move deltas and bounded swaps avoid an all-pairs collection scan.
        for _ in range(budget.passes):
            search["passes_evaluated"] += 1
            legal_moves = 0
            best_score, best_move = (0.0, 0.0), None
            candidates = {True: [], False: []}
            for key in order:
                removing = key in selected
                sign = -1 if removing else 1
                changes = {name: sign * value for name, value in vectors[key].items()}
                score = improvement(sign * sizes[key], changes)
                search["move_scores_evaluated"] += 1
                candidates[removing].append((score, key))
                if 0 < len(selected) + sign < len(sizes):
                    legal_moves += 1
                if 0 < len(selected) + sign < len(sizes) and score < best_score:
                    best_score, best_move = score, (key, None)

            def shortlist(items):
                seen, result = set(), []
                for _, key in sorted(items, key=lambda item: (item[0], ranks[item[1]])):
                    signature = signatures[key]
                    if signature not in seen:
                        seen.add(signature)
                        result.append(key)
                    if len(result) == shortlist_limit:
                        break
                return result

            removals, additions = shortlist(candidates[True]), shortlist(candidates[False])
            removal_signatures = len({signatures[key] for _, key in candidates[True]})
            addition_signatures = len({signatures[key] for _, key in candidates[False]})
            limited = removal_signatures > shortlist_limit or addition_signatures > shortlist_limit
            search["legal_moves_evaluated"] += legal_moves
            search["shortlist_limited_passes"] += limited
            search["last_pass"] = {
                "selected_groups": len(selected),
                "legal_moves_evaluated": legal_moves,
                "swap_pairs_evaluated": len(removals) * len(additions),
                "removal_signatures": removal_signatures,
                "addition_signatures": addition_signatures,
                "removal_shortlist": len(removals),
                "addition_shortlist": len(additions),
                "shortlist_limited": limited,
                "accepted": None,
            }
            for left in removals:
                for right in additions:
                    changes = dict(vectors[right])
                    for name, value in vectors[left].items():
                        changes[name] = changes.get(name, 0) - value
                    score = improvement(sizes[right] - sizes[left], changes)
                    search["swap_pairs_evaluated"] += 1
                    if score < best_score:
                        best_score, best_move = score, (left, right)
            if best_move is None:
                break
            action = "move" if best_move[1] is None else "swap"
            search["accepted_" + action + "s"] += 1
            search["last_pass"]["accepted"] = action
            for key in best_move:
                if key is None:
                    continue
                sign = -1 if key in selected else 1
                count += sign * sizes[key]
                for name, value in vectors[key].items():
                    counts[name] += sign * value
                selected.symmetric_difference_update({key})
            passes += 1
        else:
            capped = True
            search["termination"] = "pass_limit_reached"
            search["limits_reached"].append("pass_budget")
        assignments = {key: "validation" if key in selected else "train" for key in sorted(sizes)}
    if search["shortlist_limited_passes"]:
        search["limits_reached"].append("swap_shortlist_budget")
    balance = balance_report(included, assignments, settings.validation_ratio)
    return {
        "algorithm": "semantic-groups-v1" if semantic else "seeded-group-count-v1",
        "strategy": settings.split_strategy,
        "seed": settings.seed,
        "validation_ratio": settings.validation_ratio,
        "assignments": assignments,
        "optimization_passes": passes,
        "search_limit_reached": capped,
        "balance": balance,
        "diagnostics": {
            "schema_version": 1 if budget == SplitSearchBudget() else 2,
            "objective": _objective_definition(totals),
            "start": start,
            "end": _objective_values(
                sizes, vectors, totals, assignments, settings.validation_ratio
            ),
            "search": search,
            "structure": _structure(included, sizes, balance, settings.validation_ratio),
        },
    }


def _same_values(actual, expected) -> bool:
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and actual.keys() == expected.keys()
            and all(_same_values(actual[key], value) for key, value in expected.items())
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(_same_values(left, right) for left, right in zip(actual, expected, strict=True))
        )
    if isinstance(expected, float):
        return type(actual) in {int, float} and actual == expected
    return type(actual) is type(expected) and actual == expected


def verify_split_diagnostics(included: list[tuple[str, dict]], plan: dict) -> None:
    """Check recorded measurements/accounting without rerunning semantic search.

    Historical plans without this optional field retain their original replay.
    Search counters describe recorded effort; they are not a proof of optimality.
    """
    if "diagnostics" not in plan:
        return
    try:
        diagnostics = plan["diagnostics"]
        if not isinstance(diagnostics, dict) or type(diagnostics.get("schema_version")) is not int:
            raise ValueError("Malformed split diagnostics schema")
        if diagnostics["schema_version"] not in {1, 2}:
            raise ValueError("Unsupported split diagnostics schema")
        recorded_budget = diagnostics["search"]["budgets"]
        budget = (
            SplitSearchBudget()
            if diagnostics["schema_version"] == 1
            else SplitSearchBudget(
                recorded_budget["passes"], recorded_budget["swap_representatives_per_side"]
            )
        )
        if diagnostics["schema_version"] == 2 and budget == DEFAULT_SEARCH_BUDGET:
            raise ValueError("Split diagnostics schema2 requires a nondefault search budget")
        settings = ExportConfig(
            seed=plan["seed"],
            validation_ratio=plan["validation_ratio"],
            split_strategy=plan["strategy"],
        )
        sizes = Counter(key for key, _ in included)
        vectors = {key: Counter() for key in sizes}
        for key, member in included:
            vectors[key].update(_features(member))
        totals = Counter()
        for vector in vectors.values():
            totals.update(vector)
        assignments = plan["assignments"]
        if assignments.keys() != sizes.keys() or any(
            value not in {"train", "validation"} for value in assignments.values()
        ):
            raise ValueError("Split diagnostics assignments do not match included groups")
        initial = assign_splits(dict(sizes), settings)
        expected = {
            "objective": _objective_definition(totals),
            "start": _objective_values(sizes, vectors, totals, initial, settings.validation_ratio),
            "end": _objective_values(
                sizes, vectors, totals, assignments, settings.validation_ratio
            ),
            "structure": _structure(
                included,
                sizes,
                balance_report(included, assignments, settings.validation_ratio),
                settings.validation_ratio,
            ),
        }
        for key, value in expected.items():
            if not _same_values(diagnostics[key], value):
                raise ValueError(f"Split diagnostics {key} does not reconcile")
        search = diagnostics["search"]
        baseline = _search_diagnostics(settings, sizes, totals, budget)
        for key in ("attempted", "not_attempted_reasons", "budgets"):
            if not _same_values(search[key], baseline[key]):
                raise ValueError(f"Split diagnostics search {key} does not reconcile")
        algorithm = (
            "semantic-groups-v1"
            if settings.split_strategy == "semantic" and totals
            else "seeded-group-count-v1"
        )
        if plan["algorithm"] != algorithm:
            raise ValueError("Split diagnostics algorithm does not reconcile")
        if (
            type(plan["optimization_passes"]) is not int
            or type(plan["search_limit_reached"]) is not bool
        ):
            raise ValueError("Invalid recorded split optimization accounting")
        if not baseline["attempted"]:
            if (
                not _same_values(search, baseline)
                or plan["optimization_passes"]
                or plan["search_limit_reached"]
                or assignments != initial
            ):
                raise ValueError("Unattempted split search reports performed work")
            return
        if not plan["optimization_passes"] and assignments != initial:
            raise ValueError("Unchanged split search reports different assignments")
        _verify_search_accounting(
            search,
            plan,
            sizes,
            vectors,
            initial,
            budget,
        )
    except (KeyError, TypeError, AttributeError, OverflowError) as exc:
        raise ValueError("Malformed recorded split diagnostics") from exc


def _verify_search_accounting(
    search: dict, plan: dict, sizes, vectors, initial, budget=DEFAULT_SEARCH_BUDGET
) -> None:
    shortlist_limit = budget.swap_representatives_per_side
    groups = len(sizes)
    final_groups = {key for key, split in plan["assignments"].items() if split == "validation"}
    final_selected = len(final_groups)
    if not 0 < final_selected < groups:
        raise ValueError("Attempted split search must retain nonempty train and validation groups")
    count_keys = (
        "passes_evaluated",
        "accepted_moves",
        "accepted_swaps",
        "move_scores_evaluated",
        "legal_moves_evaluated",
        "swap_pairs_evaluated",
        "shortlist_limited_passes",
    )
    if any(type(search[key]) is not int or search[key] < 0 for key in count_keys):
        raise ValueError("Invalid split search counters")
    passes = search["passes_evaluated"]
    accepted = search["accepted_moves"] + search["accepted_swaps"]
    capped = search["termination"] == "pass_limit_reached"
    if (
        not 1 <= passes <= budget.passes
        or accepted != plan["optimization_passes"]
        or capped != plan["search_limit_reached"]
        or search["termination"] not in {"pass_limit_reached", "no_improving_candidate"}
        or passes != accepted + (not capped)
        or capped
        and passes != budget.passes
        or search["move_scores_evaluated"] != passes * groups
        or search["legal_moves_evaluated"] > passes * groups
        or search["swap_pairs_evaluated"] > passes * shortlist_limit**2
        or search["shortlist_limited_passes"] > passes
    ):
        raise ValueError("Split search accounting does not reconcile")
    limits = (["pass_budget"] if capped else []) + (
        ["swap_shortlist_budget"] if search["shortlist_limited_passes"] else []
    )
    if search["limits_reached"] != limits:
        raise ValueError("Split search budget observations do not reconcile")
    initial_selected = sum(split == "validation" for split in initial.values())
    group_change = final_selected - initial_selected
    if (
        abs(group_change) > search["accepted_moves"]
        or (search["accepted_moves"] - group_change) % 2
    ):
        raise ValueError("Split move accounting does not reconcile with selected groups")
    last = search["last_pass"]
    keys = (
        "selected_groups",
        "legal_moves_evaluated",
        "swap_pairs_evaluated",
        "removal_signatures",
        "addition_signatures",
        "removal_shortlist",
        "addition_shortlist",
    )
    if any(type(last[key]) is not int or last[key] < 0 for key in keys):
        raise ValueError("Invalid final split search pass counters")
    selected = last["selected_groups"]
    legal = (selected if selected > 1 else 0) + (groups - selected if selected < groups - 1 else 0)
    limited = max(last["removal_signatures"], last["addition_signatures"]) > shortlist_limit
    if (
        not 0 < selected < groups
        or not 1 <= last["removal_signatures"] <= selected
        or not 1 <= last["addition_signatures"] <= groups - selected
        or last["removal_shortlist"] != min(shortlist_limit, last["removal_signatures"])
        or last["addition_shortlist"] != min(shortlist_limit, last["addition_signatures"])
        or last["swap_pairs_evaluated"] != last["removal_shortlist"] * last["addition_shortlist"]
        or last["legal_moves_evaluated"] != legal
        or not _same_values(last["shortlist_limited"], limited)
        or limited
        and not search["shortlist_limited_passes"]
        or last["swap_pairs_evaluated"] > search["swap_pairs_evaluated"]
        or legal > search["legal_moves_evaluated"]
        or capped
        and last["accepted"] not in {"move", "swap"}
        or not capped
        and last["accepted"] is not None
        or last["accepted"] == "move"
        and not search["accepted_moves"]
        or last["accepted"] == "swap"
        and not search["accepted_swaps"]
        or last["accepted"] in {None, "swap"}
        and selected != final_selected
        or last["accepted"] == "move"
        and (
            not legal
            or abs(selected - final_selected) != 1
            or abs(selected - initial_selected) > search["accepted_moves"] - 1
        )
        or not limited
        and search["shortlist_limited_passes"] == passes
        or passes == 1
        and (
            legal != search["legal_moves_evaluated"]
            or last["swap_pairs_evaluated"] != search["swap_pairs_evaluated"]
            or int(limited) != search["shortlist_limited_passes"]
        )
    ):
        raise ValueError("Final split search pass does not reconcile")
    signatures = {key: (sizes[key], tuple(sorted(vectors[key].items()))) for key in sizes}
    if not capped and (
        last["removal_signatures"] != len({signatures[key] for key in final_groups})
        or last["addition_signatures"]
        != len({signatures[key] for key in sizes if key not in final_groups})
    ):
        raise ValueError("Terminal split signature counts do not match saved assignments")
    distinct_signatures = len(set(signatures.values()))
    limited_passes = search["shortlist_limited_passes"]
    if limited_passes and (groups <= shortlist_limit + 1 or distinct_signatures <= shortlist_limit):
        raise ValueError("Recorded split shortlist limits are impossible for these groups")
    if distinct_signatures > 2 * shortlist_limit and limited_passes != passes:
        raise ValueError("Every split search pass must limit these distinct signature shortlists")
    prior_passes = passes - 1
    prior_limited = limited_passes - int(limited)
    minimum_legal = 0 if groups == 2 else groups - 1
    maximum_legal = 0 if groups == 2 else groups - 1 if groups == 3 else groups
    maximum_swaps = min(shortlist_limit, distinct_signatures, groups // 2) * min(
        shortlist_limit, distinct_signatures, (groups + 1) // 2
    )
    minimum_swaps = max(1, min(shortlist_limit, distinct_signatures - 1))
    minimum_swap_work = (
        last["swap_pairs_evaluated"]
        + prior_passes * minimum_swaps
        + prior_limited * (shortlist_limit - minimum_swaps)
    )
    if (
        not 0 <= prior_limited <= prior_passes
        or not legal + prior_passes * minimum_legal
        <= search["legal_moves_evaluated"]
        <= legal + prior_passes * maximum_legal
        or not minimum_swap_work
        <= search["swap_pairs_evaluated"]
        <= last["swap_pairs_evaluated"] + prior_passes * maximum_swaps
        or search["accepted_moves"] > search["legal_moves_evaluated"]
        or search["accepted_swaps"] > search["swap_pairs_evaluated"]
    ):
        raise ValueError("Split search totals do not cover the recorded passes and accepted work")
