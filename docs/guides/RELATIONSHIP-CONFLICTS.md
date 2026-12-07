# Understand a relationship conflict

A **distinct** judgment conflicts when the selected inventory and related
judgments still connect its two images. The rejection now identifies the disputed
pair and a deterministic shortest connecting path. Each step names both source
paths and full content hashes, and distinguishes an attempted judgment from a
saved judgment or an inventory-derived exact-byte relationship.

The attempted judgment is not saved. The explanation is bound to the review
revision, inventory manifest and similarity run used for that check; it is not a
fresh scan of every image on the path. Inactive historical relationships with
different content identities remain historical evidence.

## In the reviewer

Open **Related pairs** and save your relationship decision as usual. On a graph
conflict, the status receives focus and **Why this decision conflicts** explains
the distinct pair and connecting steps. Expand **Content identities** to inspect
the full hashes; the context disclosure identifies the source and inventory.

Your draft remains intact. Choose **Keep editing this pair** to return to its
reason. To inspect an existing judgment, use the explicitly labelled **Discard
pair edits and inspect saved…** action. It replaces the draft only after that
exact pair loads successfully. A failed or mismatched read preserves the original
draft and explanation so you can retry. If saved reviews advanced, the loaded
comparison shows its current revision separately from the rejected revision.

Inspecting a relationship does not change it. Reconsider a saved judgment only
when your image review supports that change; any correction is a separate save.
The comparison is standalone, so **Reload pair queue** restores queue navigation
and Save and next. See [pair keyboard review](PAIR-REVIEW.md).

Exact-byte aliases always share a group. An exact-byte step has no editable
relationship edge. When that is the entire connection, changing other related
judgments cannot separate the aliases; reconsider the attempted distinct decision.
The application does not automatically reset or clear any relationship.

## In commands and integrations

Existing review commands retain their arguments and error exit code:

```powershell
dataset review --run <similarity-run> --config <config.toml> --link a.png c.png --decision distinct --reason "Different images" --json
```

A graph rejection exits with code **2**. Human-readable CLI errors include the
path and full identities. With `--json`, ordinary review additionally returns an
`error` string and `relationship_conflict` object on stdout. The live reviewer
returns the same fields with HTTP **400**. Stale review revisions remain separate
HTTP **409** responses; malformed input and changed source content do not acquire
a graph explanation merely because a relationship would also conflict.

The versioned witness contains `review_revision`, `source`,
`inventory_manifest_sha256`, `similarity_run`, the `attempted` record,
`distinct_pair`, ordered `path` and `editable_pairs`. Path steps are `exact` or
`related`; origins are `inventory`, `saved` or `attempted`. Consumers should retain
the identities and revision together, and inspect current saved values before
making a separate correction.

Guarded `dataset review-history restore --apply` reuses this explanation when a
historical restoration would create a contradiction. Its existing failed-result
envelope remains intact, with an additional `relationship_conflict` field in JSON.
Its preview checksum, revision guard and explicit actor requirements still apply.
See [review-history recovery](REVIEW-HISTORY.md).

Rejections preserve review decisions/history, source images and published
artifacts. Existing coordination lockfiles and ordinary CLI diagnostic logs may
still be created. This feature neither changes grouping policy nor grants human
dataset acceptance.
