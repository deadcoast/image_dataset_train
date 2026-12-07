# Understand split balance

The QA report's **Split coverage** section explains the saved allocation: the
requested validation share, balance before and after semantic search, work
performed and why search stopped. Related images remain in the same group.
These diagnostics do not change which images belong to either split.

For an exported dataset, the report uses its saved `splits.json` and saved split
settings. Changing the current configuration does not recalculate that export.
A group preview records the allocation calculated for that preview. Older
exports and QA reports remain readable; missing historical diagnostics are shown
as **not recorded**, rather than inferred from today's settings.

## What the objective measures

The allocator compares two objectives in order:

1. Minimize the absolute difference between validation image count and the target
   image count (`all included images × requested validation ratio`).
2. When the primary change ties, improve category balance. For each reviewed label
   or subset, square the difference between its actual validation fraction and
   the requested ratio. Average these errors within each family, then add the
   label-family and subset-family means.

A label or subset only contributes when it has reviewed evidence. Missing
annotations differ from reviewed empty choices. The secondary objective is not
one mean over all labels and subsets: each family present has equal weight.
An improvement in image count can increase category error because the first
objective takes priority. Candidate changes are rounded to 12 decimal places
before comparison; the displayed starting and ending values measure the allocation.

## Why search stopped

The standard semantic search has a budget of 32 accepted improvements.
Each evaluated round scores group moves and considers swaps between at most
64 distinct size/annotation signatures on each side, or 4,096 swap pairs.
These are the standard algorithm limits. [Split candidate comparison](SPLIT-CANDIDATES.md)
can explicitly request smaller budgets; its saved diagnostics and report show the
chosen limits. Ordinary export behavior retains the standard budget.

- **Not attempted:** the size strategy was selected, there were no reviewed
  strata, no validation split was requested, or fewer than two groups existed.
- **No improving candidate:** the inspected moves and shortlisted swaps offered
  no strict improvement. This does not prove a global optimum.
- **Pass budget reached:** the recorded improvement budget was used. Another neighborhood
  was not checked. A limited swap shortlist is reported separately.

Accepted moves plus accepted swaps equal the existing optimization-pass count.
Evaluated rounds also include the final unsuccessful scan, when one occurred.
Scored moves include those used for shortlisting; only legal moves can be accepted.

## Structural limits

A category confined to one indivisible group cannot appear in both splits.
When validation ratio is zero, its absence from validation is intentional.
Fractional image targets cannot be met exactly with whole images, and group
boundaries add constraints. The report does not claim that every other target is
attainable: general whole-group target feasibility is not evaluated.

Annotation gaps, reviewed images with no eligible category features, zero targets
and single-group categories are shown separately from search limits. Category
links continue to inspect their images. Split balance is technical evidence;
it does not establish training quality or human dataset acceptance.
