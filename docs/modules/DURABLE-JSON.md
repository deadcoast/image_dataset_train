# Durable JSON writes and recovery

Dataset preparation metadata, saved reviews, settings, model metadata and recovery
receipts use one dependency-free JSON writer. Its existing import locations in
`diagnostics` and `model_bundle` remain compatible aliases.

The writer keeps the established format: UTF-8, sorted keys, two-space indentation,
unescaped Unicode and one trailing LF. Existing supported JSON values and caller
validation remain unchanged. This does not introduce a new artifact schema.

## Publication and ownership

Each call creates its own `.pending-*` file in the destination directory. It
serializes the complete document, flushes Python buffers, synchronizes the file,
and closes it before publication. By default, publication replaces the
destination. A failure before replacement leaves the previous destination bytes
intact, or leaves it absent if none existed.

Explicit `overwrite=False` publishes the synchronized temporary file through an
exclusive hard link. An existing destination survives, including one created by
a concurrent writer. The temporary link is removed after successful publication.
Filesystems without this operation fail clearly; there is no copy or replacement
fallback. Saved [split comparisons](SPLIT-CANDIDATES.md) use this mode and reject a
known existing destination before staging.

The writer owns only its descriptor, stream and temporary file. It does not scan
or remove other pending artifacts. Existing review locks, revision checks and
operation transactions still belong to their callers; an atomic replacement is
not a concurrent-writer conflict check.

## When a write fails

The original exception and its type are retained. For failures caught by the
writer, recovery context identifies the destination, failed stage and temporary
file. Before replacement, cleanup is attempted without replacing the original
failure with a second cleanup error. If cleanup fails, the
error identifies the retained path; that file is incomplete work, not a published
receipt or permission to replace another artifact.

Once replacement begins, an interruption can leave its outcome uncertain. The
writer leaves the former temporary pathname alone because it may already have
been reused by another operation. Replacement errors conservatively retain this
path too. Inspect the destination and reported pending path before retrying;
the error does not imply that replacement was rolled back or that old bytes remain.

Exclusive publication can also have an uncertain outcome if linking raises after
the operation succeeds. A failure while removing the temporary link means the
destination was published but cleanup is unconfirmed. The writer leaves the
target and pending names untouched for inspection. If both names exist, they may
share the same file: do not edit either as an independent recovery copy. No
rollback or automatic retry is performed.

A descriptor-close error reports that closure is unconfirmed. The writer does not
retry a descriptor number that the operating system may already have released.

Correct the reported storage problem and retry the original operation. Use its
normal reload or conflict checks first when another process may have saved newer
state. A retry allocates a fresh temporary file and leaves previously retained
evidence alone. Do not rename an old pending file over current saved data.

The local command diagnosis and write-error responses include the recovery context.
A settings save that fails before replacement keeps the previously saved and
selected directory. After an uncertain replacement, inspect and reload settings
before retrying. Other operations retain their existing transaction and recovery
behavior; the writer does not roll back work performed before metadata publication.

## Verification boundary

Generated fault tests cover serialization, writing, flushing, synchronization,
closing, replacement, exclusive linking and cleanup, with representative callers
and an isolated installed package. Source images and existing judgment records
are preserved.

File synchronization followed by replacement or explicit exclusive publication
is the supported local write contract.
Directory metadata synchronization, hardware power-loss survival, network-filesystem
guarantees and concurrent-writer coordination are separate concerns. This source
change does not grant human dataset acceptance or alter reviewer attribution.
