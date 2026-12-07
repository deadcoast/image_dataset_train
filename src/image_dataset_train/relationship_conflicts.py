"""Explain a rejected relationship using the checked inventory and candidate graph.

This module builds one witness after the existing group validator finds a conflict.
It does not decide group membership, read source files, or change review records.
"""

from __future__ import annotations

import copy
import json
from collections import defaultdict, deque


class RelationshipConflict(ValueError):
    """A rejected review has a deterministic, inventory-bound graph witness."""

    def __init__(self, witness: dict):
        self.witness = copy.deepcopy(witness)
        super().__init__(format_relationship_conflict(self.witness))

    def payload(self) -> dict:
        return {"error": str(self), "relationship_conflict": copy.deepcopy(self.witness)}


def relationship_witness(
    *,
    source: str,
    inventory_manifest_sha256: str,
    similarity_run: str,
    revision: int,
    rows: dict[str, dict],
    active_pairs: dict[str, dict],
    distinct: dict,
    attempted_kind: str,
    attempted_key: str,
    attempted_record: dict | None,
) -> dict:
    """Return a shortest connecting path, with stable ordering for equal choices.

    Exact-byte components are expanded once, avoiding a quadratic alias clique.
    ``rows`` and ``active_pairs`` come from the same eligibility checks as _groups.
    The candidate graph includes the attempted replacement, but no history write.
    """

    def node(path):
        return {"source_path": path, "sha256": rows[path]["sha256"]}

    def origin(key):
        return "attempted" if attempted_kind == "pairs" and key == attempted_key else "saved"

    def pair_edge(key, pair):
        return {
            "pair_id": key,
            "decision": pair["decision"],
            "origin": origin(key),
            "left": node(pair["left_source_path"]),
            "right": node(pair["right_source_path"]),
        }

    related = defaultdict(list)
    aliases = defaultdict(list)
    for path in sorted(rows):
        aliases[rows[path]["sha256"]].append(path)
    distinct_key = None
    for key, pair in sorted(active_pairs.items()):
        left, right = pair["left_source_path"], pair["right_source_path"]
        if pair["decision"] == "related":
            related[left].append((right, key))
            related[right].append((left, key))
        elif (
            pair["decision"] == "distinct"
            and left == distinct["left"]
            and right == distinct["right"]
        ):
            distinct_key = key
    if distinct_key is None:
        raise ValueError("Cannot explain a conflict without its active distinct relationship")

    left, right = distinct["left"], distinct["right"]
    previous: dict[str, tuple[str, dict] | None] = {left: None}
    queue = deque([left])
    expanded_hashes = set()
    while queue and right not in previous:
        current = queue.popleft()
        candidates = []
        for neighbor, key in related[current]:
            edge = pair_edge(key, active_pairs[key])
            edge.update(kind="related", left=node(current), right=node(neighbor))
            candidates.append((neighbor, "related", key, edge))
        digest = rows[current]["sha256"]
        if digest not in expanded_hashes:
            expanded_hashes.add(digest)
            for neighbor in aliases[digest]:
                if neighbor != current:
                    edge = {
                        "kind": "exact",
                        "origin": "inventory",
                        "left": node(current),
                        "right": node(neighbor),
                    }
                    candidates.append((neighbor, "exact", "", edge))
        for neighbor, _, _, edge in sorted(candidates, key=lambda item: item[:3]):
            if neighbor not in previous:
                previous[neighbor] = (current, edge)
                queue.append(neighbor)
    if right not in previous:
        raise ValueError("Cannot explain a conflict without a connecting relationship path")
    path = []
    cursor = right
    while cursor != left:
        cursor, edge = previous[cursor]
        path.append(edge)
    path.reverse()

    distinct_pair = pair_edge(distinct_key, active_pairs[distinct_key])
    editable = {
        edge["pair_id"]: pair_edge(edge["pair_id"], active_pairs[edge["pair_id"]])
        for edge in [distinct_pair, *path]
        if edge["origin"] == "saved"
    }
    return {
        "schema_version": 1,
        "review_revision": revision,
        "source": source,
        "inventory_manifest_sha256": inventory_manifest_sha256,
        "similarity_run": similarity_run,
        "attempted": {
            "kind": attempted_kind,
            "key": attempted_key,
            "record": copy.deepcopy(attempted_record),
        },
        "distinct_pair": distinct_pair,
        "path": path,
        "editable_pairs": [editable[key] for key in sorted(editable)],
        "source_revalidated": False,
    }


def format_relationship_conflict(witness: dict) -> str:
    """Use quoted paths and full identities in the existing human error channel."""

    def describe(node):
        return f"{json.dumps(node['source_path'], ensure_ascii=False)} [sha256:{node['sha256']}]"

    distinct = witness["distinct_pair"]
    lines = [
        "Decision conflicts with an existing group. No decision was saved.",
        f"Review revision {witness['review_revision']}; inventory "
        f"{witness['inventory_manifest_sha256']}. Path evidence is inventory-bound.",
        f"Distinct pair ({distinct['origin']}, {distinct['pair_id']}): "
        f"{describe(distinct['left'])} <-> {describe(distinct['right'])}.",
        "Connecting path:",
    ]
    for index, edge in enumerate(witness["path"], 1):
        relation = (
            "identical bytes, inventory"
            if edge["kind"] == "exact"
            else f"related, {edge['origin']}, {edge['pair_id']}"
        )
        lines.append(
            f"{index}. {describe(edge['left'])} -- {relation} --> {describe(edge['right'])}"
        )
    if witness["editable_pairs"]:
        lines.append(
            "Inspect the saved relationships in this witness and reconsider only a judgment "
            "you find mistaken. No relationship was reset automatically."
        )
    else:
        lines.append(
            "Exact-byte aliases must stay together. This path has no saved relationship "
            "to edit; reconsider the attempted distinct decision."
        )
    return "\n".join(lines)
