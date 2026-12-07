"""Saved split explanations retain their selected snapshot and historical limits."""

import json
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest
from test_exports import reviewed as reviewed
from test_reviewer_recovery_ui import HARNESS as REVIEWER_HARNESS

import image_dataset_train.qa as qa_module
from image_dataset_train.config import ExportConfig
from image_dataset_train.exporting import export_dataset, verify_export
from image_dataset_train.inventory import file_sha256
from image_dataset_train.qa import create_qa, read_qa, render_qa
from image_dataset_train.splitting import SplitSearchBudget, assign_splits, plan_splits

ASSETS = Path(__file__).parents[1] / "src/image_dataset_train"


def _snapshot(root):
    return {
        str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()
    }


def _no_planning(*args, **kwargs):
    raise AssertionError("A saved export or QA report must never be optimized again")


def _rewrite_checked_json(run, name, value):
    (run / name).write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    metadata = json.loads((run / "run.json").read_text(encoding="utf-8"))
    metadata["files"][name] = file_sha256(run / name)
    (run / "run.json").write_text(json.dumps(metadata), encoding="utf-8")


def test_group_preview_records_its_actual_settings_and_readback_never_replans(
    reviewed, monkeypatch
):
    config, groups, drafts = reviewed
    selected = replace(config, export=replace(config.export, seed=51, validation_ratio=0.5))
    members = [
        (group["group_id"], member)
        for line in (groups / "groups.jsonl").read_text(encoding="utf-8").splitlines()
        for group in [json.loads(line)]
        for member in group["members"]
        if member["review_decision"] == "include"
    ]
    expected = plan_splits(members, selected.export)
    protected = {root: _snapshot(root) for root in (config.source, config.reviews, groups)}
    report, _ = create_qa(selected, groups, captions_run=drafts, seed=999)
    monkeypatch.setattr(qa_module, "plan_splits", _no_planning)
    _, data = read_qa(report)
    recorded = data["coverage"]["split_diagnostics"]
    assert recorded == {
        "state": "recorded",
        "source": "group_preview",
        "input_run_id": json.loads((groups / "run.json").read_text())["run_id"],
        "algorithm": expected["algorithm"],
        "strategy": expected["strategy"],
        "seed": 51,
        "validation_ratio": 0.5,
        "diagnostics": expected["diagnostics"],
    }
    assert data["summary"]["seed"] == 999  # Pilot seed is a different setting.
    assert {k: v for k, v in data["coverage"].items() if k != "split_diagnostics"} == expected[
        "balance"
    ]
    assert all(_snapshot(root) == before for root, before in protected.items())
    assert not data["summary"]["human_accepted"]


@pytest.mark.parametrize("historical", [False, True])
def test_export_report_keeps_frozen_diagnostics_despite_settings_drift(
    reviewed, monkeypatch, historical
):
    config, groups, drafts = reviewed
    output, _ = export_dataset(config, groups, captions_run=drafts)
    saved = json.loads((output / "splits.json").read_text(encoding="utf-8"))
    if historical:
        saved.pop("diagnostics")
        _rewrite_checked_json(output, "splits.json", saved)
    assert verify_export(output)["verified"]
    selected = replace(
        config, export=replace(config.export, seed=71, validation_ratio=0, split_strategy="size")
    )
    config.source.rename(config.source.with_name("offline-source"))
    before = _snapshot(output)
    monkeypatch.setattr(qa_module, "plan_splits", _no_planning)
    report, summary = create_qa(selected, output, seed=999)
    _, data = read_qa(report)
    recorded = data["coverage"]["split_diagnostics"]
    assert recorded["source"] == "published_export"
    assert recorded["input_run_id"] == json.loads((output / "run.json").read_text())["run_id"]
    assert recorded["state"] == ("not_recorded" if historical else "recorded")
    assert recorded["diagnostics"] == saved.get("diagnostics")
    for key in ("algorithm", "strategy", "seed", "validation_ratio"):
        assert recorded[key] == saved[key]
    assert recorded["seed"] != summary["seed"]
    assert {k: v for k, v in data["coverage"].items() if k != "split_diagnostics"} == saved[
        "balance"
    ]
    assert _snapshot(output) == before
    assert not summary["human_accepted"]


def test_old_qa_without_split_diagnostics_remains_readable_and_unchanged(reviewed, monkeypatch):
    config, groups, drafts = reviewed
    report, _ = create_qa(config, groups, captions_run=drafts)
    coverage = json.loads((report / "coverage.json").read_text(encoding="utf-8"))
    coverage.pop("split_diagnostics")
    _rewrite_checked_json(report, "coverage.json", coverage)
    before = _snapshot(report)
    monkeypatch.setattr(qa_module, "plan_splits", _no_planning)
    _, data = read_qa(report)
    assert "split_diagnostics" not in data["coverage"]
    rendered = render_qa(data)
    assert 'id="splitSearchOutcome"' in rendered
    assert _snapshot(report) == before


def _presentation_fixture(scenario):
    def member(labels=None, subset="solo", **fields):
        return {
            "labels": labels if labels is not None else ["portrait"],
            "subset": subset,
            "labels_reviewed": True,
            "subset_reviewed": True,
            **fields,
        }

    settings = ExportConfig(seed=51, validation_ratio=0.25)
    included = [(str(index), member()) for index in range(4)]
    if scenario == "size":
        settings = replace(settings, split_strategy="size")
    elif scenario == "zero":
        settings = replace(settings, validation_ratio=0)
        included = [("one", member())]
    elif scenario == "single":
        included = [("one", member())]
    elif scenario == "empty":
        included = []
    elif scenario == "annotations":
        included = [
            ("a", member([], None, labels_reviewed=False, subset_reviewed=False)),
            ("b", member([], None)),
            ("c", member(["known"], None)),
            ("d", member(["unreviewed"], "unknown", labels_reviewed=False, subset_reviewed=False)),
        ]
    elif scenario == "no_categories":
        included = [(str(index), member([], None)) for index in range(4)]
    elif scenario == "escaped_category":
        included = [("one", member(["<script>alert('category')</script>"], None))]
    elif scenario in {"pass_budget", "shortlist"}:
        settings = replace(settings, validation_ratio=0.5)
        size = 200 if scenario == "pass_budget" else 130
        initial = assign_splits({str(index): 1 for index in range(size)}, settings)
        included = [
            (key, member([split if scenario == "pass_budget" else key], None))
            for key, split in initial.items()
        ]
    plan = plan_splits(
        included,
        settings,
        budget=SplitSearchBudget(passes=4, swap_representatives_per_side=3)
        if scenario == "bounded_budget"
        else None,
    )
    coverage = {
        **plan["balance"],
        "split_diagnostics": {
            "state": "recorded",
            "source": "group_preview" if scenario == "preview" else "published_export",
            "input_run_id": "selected-snapshot-007",
            "algorithm": plan["algorithm"],
            "strategy": plan["strategy"],
            "seed": plan["seed"],
            "validation_ratio": plan["validation_ratio"],
            "diagnostics": plan["diagnostics"],
        },
    }
    if scenario == "legacy_qa":
        coverage.pop("split_diagnostics")
    elif scenario == "legacy_export":
        coverage["split_diagnostics"].update(state="not_recorded", diagnostics=None)
    elif scenario == "future_schema":
        coverage["split_diagnostics"]["diagnostics"]["schema_version"] = 99
    return {"coverage": coverage, "ratio": settings.validation_ratio}


@pytest.mark.parametrize(
    "scenario",
    [
        "semantic",
        "preview",
        "size",
        "zero",
        "single",
        "empty",
        "annotations",
        "no_categories",
        "pass_budget",
        "shortlist",
        "bounded_budget",
        "legacy_qa",
        "legacy_export",
        "future_schema",
        "escaped_category",
        "category_navigation",
        "draft_preservation",
    ],
)
def test_split_explanations_in_complete_shipped_controllers(scenario):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for complete split-report controller checks")
    result = subprocess.run(
        [node, "-", str(ASSETS), scenario],
        input=HARNESS.replace("__SPLIT_FIXTURE__", json.dumps(_presentation_fixture(scenario))),
        text=True,
        capture_output=True,
        encoding="utf-8",
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout) == {"scenario": scenario, "status": "passed"}


# Execute complete assets against the existing report DOM and request adapters.
# The only inserted values are generated split-plan data and a different pilot seed.
HARNESS = (
    REVIEWER_HARNESS.split("(async()=>{")[0]
    .replace(
        "$('data').textContent = JSON.stringify(data);",
        """const fixture = __SPLIT_FIXTURE__;
data.coverage = fixture.coverage; data.summary.validation_ratio = fixture.ratio;
data.summary.seed = 999;
data.entries.forEach(item => {item.labels=['portrait'];item.subset='solo';});
$('data').textContent = JSON.stringify(data);""",
    )
    .replace(
        "vm.runInContext(fs.readFileSync(assets+'/qa_pair_inspection.js','utf8'),context);",
        """vm.runInContext(fs.readFileSync(assets+'/qa_content.js','utf8'),context);
vm.runInContext(fs.readFileSync(assets+'/qa_pair_inspection.js','utf8'),context);""",
    )
    + r"""
function rows(id) {return $(id).children.map(row=>row.children.map(cell=>cell.textContent));}
function row(id,label) {return rows(id).find(values=>values[0]===label);}
(async()=>{
  const saved=fixture.coverage.split_diagnostics, detail=$('splitDiagnosticsDetails');
  const before=JSON.stringify(fixture);
  const outcome=$('splitSearchOutcome').textContent;
  if(['legacy_qa','legacy_export','future_schema'].includes(scenario)) {
    assert.equal(detail.hidden,true);
    assert.equal($('splitObjectives').children.length,0);
    assert.equal($('splitSearchWork').children.length,0);
    if(scenario==='future_schema') assert.match(outcome,/version.*unavailable/);
    else assert.match(outcome,/not recorded.*not been recomputed/);
    if(scenario==='legacy_qa') {
      assert.match($('splitSnapshot').textContent,/predates/);
      assert.doesNotMatch($('splitSettings').textContent,/999/);
    } else assert.match($('splitSnapshot').textContent,/Frozen export: selected-snapshot-007/);
  } else {
    assert.equal(detail.hidden,false);
    assert.match($('splitSettings').textContent,/Split seed: 51/);
    assert.doesNotMatch($('splitSettings').textContent,/999/);
    assert.match($('splitSnapshot').textContent,/selected-snapshot-007/);
    assert.match($('splitObjectiveDefinition').textContent,/Only ties.*category error/);
    assert.match($('splitObjectiveDefinition').textContent,/primary improvement can increase/);
    assert.match($('splitSearchLimits').textContent,/does not prove a global optimum/);
    const values=saved.diagnostics;
    assert.deepEqual(row('splitSearchWork','Accepted moves / swaps'),
      ['Accepted moves / swaps',values.search.accepted_moves+' / '+values.search.accepted_swaps]);
    assert.deepEqual(row('splitObjectives','Image-count error (primary)'),
      ['Image-count error (primary)',String(values.start.image_count_error),
       String(values.end.image_count_error)]);
    assert.deepEqual(row('splitSearchWork','Swap pairs evaluated'),
      ['Swap pairs evaluated',values.search.swap_pairs_evaluated]);
    if(scenario==='preview') {
      assert.match($('splitSnapshot').textContent,/Group preview.*no export is changed/);
    } else assert.match($('splitSnapshot').textContent,/Frozen export.*saved assignments/);
  }
  if(scenario==='size') assert.match(outcome,/not attempted.*image-count-only strategy/);
  if(scenario==='no_categories') {
    assert.match(outcome,/not attempted.*no reviewed labels or subsets/);
    assert.match($('splitAnnotationLimits').textContent,/Reviewed with no labels: 4/);
    assert.match($('splitAnnotationLimits').textContent,/reviewed with no assigned subset: 4/);
    assert.deepEqual(row('splitObjectives','Normalized category error (secondary)'),
      ['Normalized category error (secondary)','0','0']);
  }
  if(scenario==='zero') {
    assert.match(outcome,/not attempted.*validation ratio is zero/);
    assert.match($('splitStructuralLimits').textContent,/target is zero.*expected/);
    assert.doesNotMatch($('splitStructuralLimits').textContent,/cannot appear in both/);
    assert.ok(rows('coverage').every(values=>values[4]==='Validation disabled'));
  }
  if(scenario==='single') {
    assert.match(outcome,/not attempted.*fewer than two/);
    assert.match($('splitStructuralLimits').textContent,
      /2 reviewed categories.*cannot appear in both/);
    assert.match($('splitStructuralLimits').textContent,
      /fractional.*exact image count is impossible/);
    assert.ok(rows('coverage').every(values=>/one indivisible group/.test(values[4])));
  }
  if(scenario==='empty') {
    assert.match($('splitStructuralLimits').textContent,
      /0 indivisible groups across 0 included images/);
    assert.match(outcome,/no reviewed labels.*fewer than two/);
    assert.equal(rows('coverage')[0][0],'No reviewed categories in this snapshot.');
  }
  if(scenario==='annotations') {
    const text=$('splitAnnotationLimits').textContent;
    assert.match(text,/unreviewed labels: 2; unreviewed subset: 2/);
    assert.match(text,/Reviewed with no labels: 1; reviewed with no assigned subset: 2/);
    assert.match(text,/3 images contribute no reviewed category features/);
    assert.match(text,/Unreviewed annotations are unknown; reviewed empty choices are explicit/);
  }
  if(scenario==='pass_budget') {
    assert.match(outcome,/32-pass budget after 32 accepted changes/);
    assert.match(outcome,/no final check for further improvement/);
    assert.doesNotMatch(outcome,/No improving candidate/);
  }
  if(scenario==='shortlist') {
    assert.match(outcome,/No improving candidate.*inspected neighborhood/);
    assert.match(outcome,/shortlist limit restricted 1 pass\./);
    assert.equal(row('splitSearchWork','Swap pairs evaluated')[1],4096);
  }
  if(scenario==='bounded_budget') {
    assert.equal(saved.diagnostics.schema_version,2);
    assert.deepEqual(row('splitSearchWork','Evaluated passes / budget'),
      ['Evaluated passes / budget','1 / 4']);
    assert.deepEqual(row('splitSearchWork','Swap representatives per side / pair budget per pass'),
      ['Swap representatives per side / pair budget per pass','3 / 9']);
    assert.match($('splitSearchLimits').textContent,/Recorded budgets apply to this search/);
    assert.doesNotMatch($('splitSearchLimits').textContent,/fixed budgets/);
  }
  if(scenario==='escaped_category') {
    assert.equal($('coverage').children[0].children[0].children[0].textContent,
      "label: <script>alert('category')</script>");
    assert.equal($('coverage').querySelectorAll('script').length,0);
  }
  if(scenario==='category_navigation') {
    await initial();
    const category=$('coverage').children.find(item=>
      item.children[0].children[0]?.textContent==='label: portrait');
    category.children[0].children[0].click();
    assert.equal($('label').value,'portrait');
    assert.notEqual($('detail').hidden,true);
  }
  if(scenario==='draft_preservation') {
    await initial(); dirtyReview(); dirtyAssessment();
    vm.runInContext('renderSplitDiagnostics()',context);
    assert.equal($('editCaption').value,'unsaved caption');
    assert.equal($('assessmentNotes').value,'unsaved assessment');
    assert.equal($('conclusionNotes').value,'unsaved conclusion');
    assert.equal(controls.get().correctionDirty,true);
    assert.equal(controls.get().assessmentDirty,true);
    assert.equal(controls.get().conclusionDirty,true);
  }
  assert.equal(JSON.stringify(fixture),before,'Rendering must not change saved diagnostics');
  assert.equal(requests.filter(request=>request.options.method==='POST').length,0);
  console.log(JSON.stringify({scenario,status:'passed'}));
})().catch(error=>{console.error(error.stack||error);process.exit(1);});
"""
)
