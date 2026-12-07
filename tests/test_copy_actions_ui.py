"""Copy controls preserve checked values, selection, drafts and async identity."""

import json
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest
from test_reviewer_recovery_ui import HARNESS as REVIEWER_HARNESS

ASSETS = Path(__file__).parents[1] / "src/image_dataset_train"


def test_command_copy_controls_use_native_buttons_readonly_fields_and_live_feedback():
    class Elements(HTMLParser):
        def __init__(self):
            super().__init__()
            self.tags = {}

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if attrs.get("id"):
                self.tags[attrs["id"]] = tag, attrs

    page = Elements()
    page.feed((ASSETS / "qa_report.html").read_text(encoding="utf-8"))
    for button in ("copy", "copyTrainingCommand"):
        tag, attrs = page.tags[button]
        assert tag == "button" and attrs["type"] == "button"
        assert attrs.get("tabindex") != "-1"
    for field in ("command", "trainingCommand"):
        tag, attrs = page.tags[field]
        assert tag == "textarea" and "readonly" in attrs
        assert attrs["aria-label"] and "hidden" not in attrs
    for feedback in ("copyState", "trainingCopyStatus"):
        _, attrs = page.tags[feedback]
        assert attrs["role"] == "status" and attrs["aria-live"] == "polite"
    assert page.tags["reviewShell"][0] == page.tags["trainingShell"][0] == "select"


@pytest.mark.parametrize(
    "scenario",
    [
        "review_success",
        "review_posix",
        "legacy_missing_shell",
        "missing_command",
        "clipboard_absent",
        "clipboard_denied",
        "focus_moved",
        "duplicate_click",
        "image_change_success",
        "image_change_failure",
        "shell_change_success",
        "shell_change_failure",
        "view_change_success",
        "view_change_failure",
        "same_identity_return_success",
        "same_identity_return_failure",
        "new_copy_before_old_settles",
        "empty_selection",
        "static_legacy",
        "report_path",
        "path_manual_fallback",
        "publication_paths",
        "publication_replaced",
        "publication_failure",
        "training_command",
        "training_shell_race",
        "training_refresh_race",
        "training_unavailable",
        "receipt_paths",
        "receipt_selection_race",
        "draft_preservation",
    ],
)
def test_copy_actions_in_complete_shipped_controllers(scenario):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for complete reviewer copy controller checks")
    result = subprocess.run(
        [node, "-", str(ASSETS), scenario],
        input=HARNESS,
        text=True,
        capture_output=True,
        encoding="utf-8",
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout) == {"scenario": scenario, "status": "passed"}


# Reuse the real report DOM/controller harness; change only browser adapters and
# seeded server values. No production function is extracted or rewritten.
HARNESS = (
    REVIEWER_HARNESS.split("(async()=>{", 1)[0]
    .replace("  select() {}", "  select() { this.selected = true; }")
    .replace(
        "  click() { if (!this.disabled) return this.onclick?.({preventDefault(){}}); }",
        "  click() { if (!this.disabled) { this.focus(); "
        "return this.onclick?.({preventDefault(){}}); } }",
    )
    .replace(
        "$('data').textContent = JSON.stringify(data);",
        r"""
const exactPath = String.raw`C:\Dataset O'Brien\café & $(literal)\run`;
const commandPS = "& 'dataset' 'review-image' '--run' '" + exactPath.replaceAll("'", "''") + "'";
const commandSH = "dataset review-image --run 'C:/café & $(literal)/O'\"'\"'Brien'";
data.entries.forEach(item => item.review_commands = {powershell:commandPS+' '+item.id,
  posix:commandSH+' '+item.id,argv:['dataset','review-image','--run',exactPath,item.id],
  environment:{TRAINIME_HOME:"C:/app & saved"}});
if(scenario==='static_legacy') {
  data.session=false;
  data.entries.forEach(item=>item.review_commands={powershell:'legacy '+item.id});
} else data.qualification_report={path:exactPath,sha256:'f'.repeat(64)};
$('data').textContent = JSON.stringify(data);
""",
    )
    .replace(
        "const context = vm.createContext(",
        "const writes = [];\nconst context = vm.createContext(",
    )
    .replace(
        "navigator:{clipboard:{writeText:async()=>{}}},",
        "navigator:{clipboard:{writeText:value=>new Promise((resolve,reject)=>"
        "writes.push({value,resolve,reject}))}},",
    )
    .replace(
        "vm.runInContext(fs.readFileSync(assets+'/qa_pair_inspection.js','utf8'),context);",
        "vm.runInContext(fs.readFileSync(assets+'/qa_content.js','utf8'),context);"
        "vm.runInContext(fs.readFileSync(assets+'/qa_pair_inspection.js','utf8'),context);",
    )
)
HARNESS += r"""
vm.runInContext(fs.readFileSync(assets+'/qa_training.js','utf8'),context);
const invoke=source=>vm.runInContext(source,context);
const select=index=>controls.select(index);
const copy=()=>{ $('copy').focus(); return $('copy').onclick(); };
const forbiddenCopyMutation=()=>assert.equal(requests.filter(r=>r.options.method==='POST').length,
0);
function pathControl(id) {
  const host=typeof id==='string'?$(id):id;
  return {host,path:host.children[0],button:host.children[1].children[0],
    feedback:host.children[1].children[1],field:host.children[2]};
}
function receipt(id='old') {return {id,path:exactPath+'/'+id,receipt_run_sha256:id+'-hash',
  status:'failed',integrity:true,exact_export:true,current_pin:true,result:{error:'fixture',
  splits:{}},
  artifacts:{'result.json':'trainer-receipt/'+id+'/result.json?receipt_sha256='+id+'-hash'}};}
function training(extra={}) {return {status:'failed',export:exactPath+'/export',
export_run_sha256:'export-hash',
  verification:{images:2,groups:2},receipts:[receipt('old'),receipt('new')],latest_receipt:'old',
  pilot_assessment:null,pilot_assessment_error:'fixture unavailable',pin:{release:'fixture',
  revision:'pin',requirements_sha256:'deps'},
  receipt_root:exactPath+'/receipts',checked_at:'now',discovery_errors:[],
  commands:{powershell:commandPS,posix:commandSH,argv:['dataset','trainer-check','--run',
  exactPath+'/export'],environment:{}},...extra};}
function renderTraining(value=training()) {context.trainingFixture=value;
invoke('renderTraining(trainingFixture)');}
function publication(revision=1) {return {status:'completed',message:'completed '+revision,
attempt_id:'attempt-'+revision,
  outputs:{groups:{path:exactPath+'/groups-'+revision,summary:{review_revision:revision,groups:2,
  review_complete:true}},
    export:{path:exactPath+'/export-'+revision,summary:{images:2,split_images:{train:2,
    validation:0}}},
    qa:{path:exactPath+'/qa-'+revision,url:'review-'+revision,summary:{images:2,pilot_images:2}}}};}
async function readyPublication(revision=1) {
  const pending=$('refreshPublication').onclick();
  take('api/pairs?decision=all').resolve({revision,groups:2,pair_counts:{},image_counts:{},
  similarity_errors:0});
  take('api/publication').resolve(publication(revision));await pending;await turn();
}
function publishControls() {
  return $('publicationOutputs').children.map(item=>pathControl(item.children.at(-1)));
}
async function accepted(pending) {const write=writes.at(-1);assert.ok(write);write.resolve();
await pending;}
async function rejected(pending) {const write=writes.at(-1);assert.ok(write);
write.reject(new Error('clipboard denied'));await pending;}
(async()=>{
  if(data.session) await initial();
  const originalRequests=requests.length;
  if(scenario==='review_success'||scenario==='review_posix') {
    if(scenario==='review_posix') {$('reviewShell').value='posix';$('reviewShell').onchange();}
    const expected=(scenario==='review_posix'?commandSH:commandPS)+' a';
    const pending=copy();assert.equal(writes[0].value,expected);
    assert.equal($('copyState').textContent,'Copying…');
    assert.equal($('copy').disabled,true);await accepted(pending);
    assert.equal($('copyState').textContent,'Copied.');assert.equal($('copy').disabled,false);
    assert.equal(document.activeElement,$('copy'));assert.equal(requests.length,originalRequests);
  } else if(scenario==='legacy_missing_shell'||scenario==='missing_command') {
    const commands=scenario==='missing_command'?"null":"{powershell:'legacy'}";
    invoke("matched[current].review_commands="+commands+"; reviewCommand()");
    if(scenario==='legacy_missing_shell') {$('reviewShell').value='posix';
    $('reviewShell').onchange();}
    assert.equal($('copy').disabled,true);assert.equal($('command').value,'');
    await $('copy').onclick();assert.equal(writes.length,0);
    assert.equal($('copyState').textContent,'');
  } else if(['clipboard_absent','clipboard_denied','focus_moved'].includes(scenario)) {
    if(scenario==='clipboard_absent') context.navigator.clipboard=undefined;
    const pending=copy();if(scenario==='focus_moved') $('editCaption').focus();
    if(scenario!=='clipboard_absent') await rejected(pending);else await pending;
    assert.match($('copyState').textContent,/Clipboard unavailable/);
    assert.doesNotMatch($('copyState').textContent,/Copied\./);
    assert.equal($('command').value,commandPS+' a');assert.equal($('command').readOnly,true);
    if(scenario==='focus_moved') assert.equal(document.activeElement,$('editCaption'));
    else {assert.equal(document.activeElement,$('command'));assert.equal($('command').selected,
    true);}
  } else if(scenario==='duplicate_click') {
    const first=copy(), second=$('copy').onclick();await second;assert.equal(writes.length,1);
    await accepted(first);
  } else if(/^(image|shell|view)_change_(success|failure)$/.test(scenario)) {
    const first=copy();
    if(scenario.startsWith('image')) select(1);
    else if(scenario.startsWith('shell')) {$('reviewShell').value='posix';
    $('reviewShell').onchange();}
    else {invoke("showPane('content')");invoke("showPane('images')");}
    const displayed=$('command').value; $('editCaption').focus();
    if(scenario.endsWith('success')) await accepted(first);else await rejected(first);
    assert.equal($('copyState').textContent,'');assert.equal($('command').value,displayed);
    assert.equal(document.activeElement,$('editCaption'));assert.equal(writes[0].value,
    commandPS+' a');
  } else if(scenario==='new_copy_before_old_settles') {
    const old=copy();$('reviewShell').value='posix';$('reviewShell').onchange();const latest=copy();
    writes[1].resolve();await latest;assert.equal($('copyState').textContent,'Copied.');
    writes[0].reject(new Error('late failure'));await old;assert.equal($('copyState').textContent,
    'Copied.');
    assert.equal($('command').value,commandSH+' a');assert.equal(document.activeElement,$('copy'));
  } else if(scenario.startsWith('same_identity_return_')) {
    const pending=copy();select(1);select(0);
    assert.equal($('command').value,commandPS+' a');$('editCaption').focus();
    if(scenario.endsWith('success')) await accepted(pending);else await rejected(pending);
    assert.equal($('copyState').textContent,'');
    assert.equal(document.activeElement,$('editCaption'));
  } else if(scenario==='empty_selection') {
    const pending=copy();controls.empty();await rejected(pending);assert.equal($('copy').disabled,
    true);
    assert.equal($('command').value,'');assert.equal($('copyState').textContent,'');
  } else if(scenario==='static_legacy') {
    assert.equal($('reportPaths').hidden,true);
    assert.equal(pathControl('reportFolder').button.disabled,true);
    const pending=copy();assert.equal(writes[0].value,'legacy a');await accepted(pending);
    assert.equal(requests.length,0);
  } else if(scenario==='report_path'||scenario==='path_manual_fallback') {
    const control=pathControl('reportFolder');assert.equal($('reportPaths').hidden,false);
    assert.equal(control.path.textContent,exactPath);assert.equal(control.button.type,'button');
    assert.match(control.button.getAttribute('aria-label'),/QA report folder/);
    assert.equal(control.field.hidden,true);const pending=control.button.click();
    assert.equal(writes[0].value,exactPath);
    if(scenario==='report_path') {await accepted(pending);
    assert.equal(control.feedback.textContent,'Copied.');}
    else {await rejected(pending);assert.equal(control.field.hidden,false);
    assert.equal(control.field.readOnly,true);
      assert.equal(control.field.value,exactPath);assert.equal(control.field.selected,true);
      assert.equal(document.activeElement,control.field);}
  } else if(scenario.startsWith('publication_')) {
    await readyPublication();const controls=publishControls();assert.equal(controls.length,3);
    $('publicationSeed').value='773';$('publicationForm').oninput({target:$('publicationSeed')});
    if(scenario==='publication_paths') {
      for(const control of controls) {const pending=control.button.click();
      assert.equal(writes.at(-1).value,control.path.textContent);await accepted(pending);}
      assert.equal($('openPublication').href,'review-1');
    } else if(scenario==='publication_replaced') {
      const pending=controls[0].button.click();await readyPublication(9);await rejected(pending);
      assert.equal(controls[0].feedback.textContent,'');
      assert.equal(publishControls()[0].path.textContent,exactPath+'/groups-9');
      assert.equal(publishControls()[0].feedback.textContent,'');
    } else {
      const pending=controls[0].button.click(), refresh=$('refreshPublication').onclick();
      take('api/pairs?decision=all').reject(new Error('disconnected'));
      take('api/publication').resolve(publication(2));
      await refresh;await accepted(pending);assert.equal(controls[0].feedback.textContent,'');
      assert.equal(controls[0].path.textContent,exactPath+'/groups-1');
      assert.equal($('openPublication').href,'review-1');
    }
    assert.equal($('publicationSeed').value,'773');
  } else if(scenario.startsWith('training_')||scenario.startsWith('receipt_')) {
    renderTraining();
    if(scenario==='training_command') {
      const pending=$('copyTrainingCommand').click();assert.equal(writes[0].value,commandPS);
      await accepted(pending);
      assert.equal($('trainingCopyStatus').textContent,'Copied.');
      const exportCopy=pathControl('trainingExport'), path=exportCopy.button.click();
      assert.equal(writes[1].value,exactPath+'/export');await accepted(path);
    } else if(scenario==='training_shell_race') {
      const pending=$('copyTrainingCommand').click();$('trainingShell').value='posix';
      $('trainingShell').onchange();
      await rejected(pending);assert.equal($('trainingCommand').value,commandSH);
      assert.equal($('trainingCopyStatus').textContent,'');
    } else if(scenario==='training_refresh_race'||scenario==='training_unavailable') {
      const pending=$('copyTrainingCommand').click(), refresh=$('refreshTraining').onclick();
      assert.equal($('copyTrainingCommand').disabled,true);
      assert.equal(pathControl('trainingExport').button.disabled,true);
      if(scenario==='training_unavailable') take('api/training').reject(new Error('offline'));
      else take('api/training').resolve(training({export:exactPath+'/new-export',
      commands:{powershell:'new exact command'}}));
      await refresh;await rejected(pending);assert.equal($('trainingCopyStatus').textContent,'');
      if(scenario==='training_unavailable') {assert.equal($('trainingContent').hidden,true);
      assert.equal($('copyTrainingCommand').disabled,true);}
      else assert.equal($('trainingCommand').value,'new exact command');
    } else if(scenario==='receipt_paths') {
      const selected=pathControl('receiptPath'), pending=selected.button.click();
      assert.equal(writes[0].value,exactPath+'/old');await accepted(pending);
      assert.equal($('receiptLinks').children[0].href,
      'trainer-receipt/old/result.json?receipt_sha256=old-hash');
    } else {
      const selected=pathControl('receiptPath'), pending=selected.button.click();
      $('receiptSelect').value='new';$('receiptSelect').onchange();
      await rejected(pending);assert.equal(selected.path.textContent,exactPath+'/new');
      assert.equal(selected.feedback.textContent,'');
      assert.notEqual(document.activeElement,selected.field);
    }
  } else if(scenario==='draft_preservation') {
    dirtyReview();$('assessmentNotes').value='unsaved assessment';
    $('assessmentForm').oninput({target:$('assessmentNotes')});
    $('conclusionNotes').value='unsaved conclusion';
    $('conclusionForm').oninput({target:$('conclusionNotes')});
    const before=JSON.stringify(controls.get()), fields=['editCaption','editLabels','editSubset',
    'editReason','assessmentNotes','conclusionNotes'];
    const values=fields.map(id=>$(id).value);const pending=copy();await rejected(pending);
    assert.equal(JSON.stringify(controls.get()),before);
    assert.deepEqual(fields.map(id=>$(id).value),values);
    assert.equal(requests.length,originalRequests);
  } else throw new Error('Unknown scenario '+scenario);
  forbiddenCopyMutation();console.log(JSON.stringify({scenario,status:'passed'}));
})().catch(error=>{console.error(error);process.exitCode=1;});
"""
