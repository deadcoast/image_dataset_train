# Trainime development

Prioritize getting from the user's images to usable training pairs and a trained
LoRA. Follow the current direction in [TODO](TODO.md). Keep source files, existing
training runs and validation images separate from new training work.

Run the smallest checks that exercise the changed behavior. After a local fix,
rerun the affected check. Reserve full regression, multi-environment package
checks and evidence bundles for integration, release, or a concrete failure that
requires them. CI already runs the full package journey. Never start GPU training
as a routine test. Distinguish an import check, a saved checkpoint, and a
completed training run.
