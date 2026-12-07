# Pair review by keyboard

Open a live reviewer with `dataset review-ui --run <qa-run>`, then choose
**Related pairs**. Decisions belong to the displayed pair and the loaded review revision.
Saving a relationship does not approve the dataset or publish a new export.

Use **Previous pair** and **Next pair** to move through the current filtered queue.
The existing page controls move between pages. Enter a reason, choose the
relationship and evaluation set, then use **Save pair decision** to save in place
or **Save and next** to save and continue to the next pair in that queue. Ordinary
Save keeps the selected pair when it still matches the filter. If it no longer
matches, choose a pair from the refreshed queue; Save does not select a replacement.

The shortcut help in the Pairs pane lists the same actions:

| Key | Action |
| --- | --- |
| J or Right arrow | Next pair |
| K or Left arrow | Previous pair |
| S | Save pair decision |
| N | Save and next |

Shortcuts are inactive while typing in a form or editable content, while a pair is
loading or saving, and outside the Pairs pane. Modified, repeated and composition
keystrokes are ignored. Buttons, form submission and shortcuts share the same
eligibility checks. Unsaved changes prevent navigation; saving requires a reason.
Image and label review retain their existing shortcuts.

When an image viewport has focus, arrow keys pan that image instead of navigating
the pair queue. Fit, 100%, zoom, drag and optional synchronization preserve the
current relationship draft. See [full-resolution pair inspection](PAIR-INSPECTION.md)
for image controls, identity checks and retry behavior.

Save and next follows the exact next pair from the current queue, including page
boundaries and a save that removes the current pair from the selected filter.
It never wraps to the beginning. Manual comparisons use ordinary Save because
they have no queue successor. A failed save preserves the selected pair and edits.

If another reviewer has changed the review revision, read the conflict message
before explicitly reloading the pair. Reload replaces that pair's unsaved form
values with the current saved values and opens a standalone comparison. Use
**Reload pair queue** to return to queue navigation and Save and next.
If saving succeeded but refreshing the queue
failed, the message says that the decision was saved and gives a recovery action;
retrying the read does not submit the decision again. A changed queue is reported
instead of silently choosing a different successor.

Navigation moves focus to the new pair's summary, keeping the shortcuts usable.
Errors and recovery
messages keep a keyboard route to the relevant action. Visible status text reports
the actual save or recovery result. These controls are covered by localized
keyboard and focus checks; a full screen-reader, contrast and accessibility audit
and human dataset acceptance remain separate.

For saved browsing, preview retry and review history, see
[review preferences](REVIEW-PREFERENCES.md), [reviewer recovery](REVIEWER-RECOVERY.md)
and [history recovery](REVIEW-HISTORY.md).

If a relationship contradicts existing groups, use the
[conflict explanation](RELATIONSHIP-CONFLICTS.md) to inspect the exact connecting
path and distinguish saved judgments from the unsaved attempt.
