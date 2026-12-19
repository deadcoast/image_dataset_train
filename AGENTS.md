# Trainime development

Follow the user's latest request through implementation and verification. Use
[TODO](TODO.md) for background. Pending human reviews do not block independent
development or testing. Keep source files, existing training runs and validation
images separate from new training work.

Do not interrupt the user for routine decisions, optional preferences or permission
to continue work they already requested. Resolve paths, datasets, base models,
checkpoints, prompts and seeds from the conversation, saved run configurations,
comparison history and linked source folders. If a recorded path is stale, check
those sources for a working copy before treating it as missing.

When several choices are reasonable, choose a reversible default, proceed and
report material assumptions with the result. Verify the output yourself. Ask
only when a necessary fact or authorization cannot be obtained independently
and the remaining work genuinely depends on it.

Keep verification windows hidden and close them when done. Inspect saved images
directly. Do not launch or leave Trainime open to present results unless the
user requests it. Respect windows the user closed.

Run the smallest checks that exercise the changed behavior. After a local fix,
rerun the affected check. Reserve full regression, multi-environment package
checks and evidence bundles for integration, release, or a concrete failure that
requires them. CI already runs the full package journey. Never start GPU training
as a routine test. Distinguish an import check, a saved checkpoint, and a
completed training run.
