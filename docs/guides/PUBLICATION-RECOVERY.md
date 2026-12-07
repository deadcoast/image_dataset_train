# Publication reconnect and recovery

Open **Publish** in the live reviewer to inspect readiness and the latest saved
publication job. **Refresh review status** reloads that information. It stays
available while publication settings and publish buttons are disabled.

If the initial load or a progress check fails, restore the local reviewer server
and select **Refresh review status**. Keep the page open to retain unsaved settings.
The last displayed outputs remain available while status is disconnected; refresh
checks the current durable job before another publication can be submitted.

Refreshing does not start or retry a publication. If a submit response is lost,
reconnect first to inspect the saved job. A running job stays locked against another
submission. A failed job retains its successful earlier outputs; an explicit
publish action uses the existing backend recovery and revision checks.

Saved job settings populate a newly opened publication form when it has not been
edited. Refreshing preserves local edits. Reloading the whole page discards unsaved
form edits and restores the last saved job settings when available.

Delayed load, progress and submit replies cannot replace newer displayed state.
The controller keeps submission ownership separate from read refreshes: refreshing
during a pending submit cannot enable a second publication. Every successful
submit is followed by a checked read, including an immediately completed job, so
its output links come from current status. An overlapping failed submit also
reconciles through a new read. Neither path retries the write.

Reconnecting an open page requires its original reviewer address and session to be
available. If a normal reviewer restart prints a different address, open that new
address; the report-bound durable job remains discoverable there. Unsaved browser
edits are not persisted across a full page reload or a new address.

Publication captures saved review revisions. A revision conflict requires a fresh
status check before explicitly publishing again; reconnect never changes reviews,
captions, assessments or dataset acceptance. Completed exports remain immutable
snapshots. See [preparation and recovery](PREPARATION.md),
[saved snapshot changes](REVIEW-CHANGES.md) and
[artifact inspection](ARTIFACT-SNAPSHOTS.md).

This delivers QOL21 and the publication-specific request-ordering portion of SC15.
Broader frontend request handling remains queued. Automated and assistant checks
do not establish human dataset acceptance.
