# Navigate qualification work

Open a saved QA report with `dataset review-ui --run <qa-run>`. Its pilot summary
and Training import view provide direct routes to outstanding evidence in that
report. Navigation reads evidence; decisions, assessments, publication and trainer
execution remain separate actions.

## Review outstanding pilot images

Use the unassessed count to open pilot images without a completed verdict,
including explicitly unreviewed records. Use the needs-attention count to open
images marked **Needs changes** or **Rejected**. Each queue retains the exact
report, image path, content hash and assessment state that supplied the count.

The existing image reviewer displays the selected queue. Ordinary image filters
are temporarily paused and retained; return to the image filters to resume them.
The temporary qualification queue is not saved as a normal browsing preference.
Queue navigation rechecks the evidence before opening an image. If an assessment
changed, refresh the qualification summary instead of continuing through an old
count. Empty queues do not substitute another image.

Reviewer attribution remains visible. Accepted assistant or legacy records can
leave both outstanding queues empty while human acceptance remains unestablished.
The existing human acceptance requirements still apply to every pilot image and
the report's conclusion. Opening an image never records a judgment.

## Inspect receipts and snapshot changes

The Training import summary opens the exact current receipt or relevant failed
receipt in its existing receipt selector, with the saved result and log links.
A historical failure retains its export and trainer-pin context; it does not
replace the current import outcome. Missing, changed or no-longer-matching targets
produce an explanation instead of selecting a different receipt. See
[artifact snapshot identity](ARTIFACT-SNAPSHOTS.md).

The snapshot-change action opens the existing Publish change inspection, bound to
the report and saved review state used for the summary. It does not publish or
repair anything. If that evidence changes, deliberately refresh it before
continuing. The existing change viewer retains image/pair membership and before/
after values; see [review changes](REVIEW-CHANGES.md).

## Drafts, failures and recovery

Save or explicitly reload an edited form before changing qualification targets.
Pending actions also respect the reviewer's busy state. A late response must not
replace a newer selection or an edit made while it was loading. Successful
navigation moves keyboard focus to its destination; a rejected target keeps the
current work and explains how to refresh.

Unavailable evidence is reported by section. Intact pilot evidence can remain
useful when trainer receipts or source access are unavailable. Restoring the exact
files and refreshing is separate from accepting a different snapshot. Static QA
reports remain saved reports; live qualification actions require the local reviewer.

These controls help reach the evidence needed for dataset preparation. They do
not establish image quality, trainer compatibility or human acceptance themselves.
