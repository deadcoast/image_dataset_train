# Inspect dataset storage

See where the application keeps models, cached scores, snapshots and recovery
copies without changing them:

```powershell
dataset storage
dataset storage --collection artwork
dataset storage --json
```

The inventory uses the selected application home and explicitly registered
workspaces. It reads current and historical job settings to find their shared
output roots. Source image directories are excluded, and links and junctions are
reported without following their targets. Unregistered sibling directories and
arbitrary paths found in metadata are not adopted as storage roots.

Use `--home` to select a different application data directory:

```powershell
dataset storage --home 'D:\Trainime data' --json
```

Selecting a collection filters the presentation. References from other registered
collections still count, including references to shared model and score roots.
Navigation commands retain the chosen home and exact collection, job or recovery
record. The command also works in the base installation without model packages.

## Understand the measurements

- **Logical bytes** measure regular-file lengths, counting each path once even
  when overlapping roots expose it more than once.
- **Distinct-file bytes** use reliable device/file identities to count hard-linked
  aliases once. Independent copies still count separately.
- **Allocated bytes** are reported only where the filesystem exposes a supported
  allocation measurement. Unsupported measurements remain unknown; the report
  preserves the known subtotal and its coverage.
- **Unique-content bytes** require an explicit content-hashing pass. They describe
  equal file contents, not shared physical allocation or reclaimable space.

For a deeper content comparison:

```powershell
dataset storage --content-hashes --json
```

Hashing streams the files inside admitted storage roots and checks for changes
during observation. It can take longer for large models and snapshots. Equal
hashes never subtract independently allocated copies from storage totals. Unknown
file identities, unreadable files and changed contents remain explicit uncertainty.

## Read references and protection separately

**Referenced** means that inspected application metadata points to the item.
The report retains the originating record and its identity. Historical jobs,
publication attempts and recovery records remain relevant even after a new job
becomes current. A recorded reference does not by itself verify its target's
contents; stale or unverifiable target identities are shown separately.

**Uncertain** covers incomplete reference evidence, unknown layouts and unverified
artifacts. Backups, pending files, retained attempts and recorded work in progress
remain protected. Completed recovery receipts do not expire their backups. The
presence or absence of a lock file does not prove that a process has stopped.

**Orphan candidate** has a narrow meaning: a verified local model bundle with no
reference found in a complete, unchanged inspected scope. This requires content
verification; default metadata inspection cannot establish it. External users of
that model remain unknown. Other unreferenced files retain their uncertainty.

This command offers no cleanup, deletion, backup expiry, repair or inference.
No result grants permission to remove data or promises an amount of freed space.

## Partial and failed inspections

Missing, malformed, unreadable or changing evidence is reported alongside the
roots that could be inspected. A partial inventory is a successful observation
with incomplete evidence, so it exits **0** and reports `status: "partial"`.
An absent application home produces an empty inventory without creating it.
Invalid arguments, an unknown collection or an unsafe home exit **2**;
cancellation exits **130**. A complete inspection can still have unsupported
allocation measurements or content hashes that were not requested. Inspect the
JSON completeness fields before using any total.

Inventory writes no registry, log, cache, lock, report or access-test file. Its
results describe a point in time. Human dataset acceptance remains separate.

Continue with [collection navigation](COLLECTIONS.md),
[recovery](RECOVERY.md) or [preparation readiness](PREPARATION-READINESS.md).
