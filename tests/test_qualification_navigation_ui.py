"""Exact qualification targets use the real reviewer controllers without writes."""

import shutil
import subprocess
from pathlib import Path

import pytest
from test_reviewer_recovery_ui import HARNESS

ASSETS = Path(__file__).parents[1] / "src/image_dataset_train"


@pytest.mark.parametrize(
    "scenario",
    [
        "pilot_filters",
        "pilot_next",
        "pilot_identity",
        "pilot_missing",
        "pilot_empty",
        "pilot_revision",
        "pilot_token",
        "pilot_membership",
        "pilot_duplicate",
        "pilot_reassessment",
        "dirty",
        "busy",
        "late_edit",
        "late_focus",
        "late_pane",
        "refresh_race",
        "refresh_focus",
        "refresh_later_focus",
        "summary_refresh_dirty",
        "summary_refresh_busy",
        "summary_late",
        "summary_failure",
        "unavailable",
        "wrong_report",
        "receipt_exact",
        "receipt_missing",
        "receipt_replaced",
        "receipt_stale",
        "receipt_historical",
        "receipt_pilot_unavailable",
        "receipt_old_load",
        "changes_exact",
        "changes_stale",
        "changes_old_load",
        "changes_paging_drift",
        "static",
    ],
)
def test_qualification_navigation_controller(scenario):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is needed for production JavaScript controller checks")
    script = HARNESS.replace(
        "$('data').textContent = JSON.stringify(data);",
        "data.qualification_report={path:'/fixture/report',sha256:'f'.repeat(64)};"
        "if(scenario!=='static')data.entries=[entry('a'),entry('b'),entry('c'),entry('d'),entry('e')];"
        "data.summary.pilot_images=data.entries.length;data.summary.images=data.entries.length;"
        "$('data').textContent = JSON.stringify(data);",
    )
    script = script.replace(
        "resolve:value=>resolve({ok:true,json:async()=>value})",
        "resolve:(value,ok=true)=>resolve({ok,json:async()=>value})",
    )
    script = script.replace(
        "const controls = vm.runInContext",
        "vm.runInContext(fs.readFileSync(assets+'/qa_training.js','utf8'),context);"
        "vm.runInContext(fs.readFileSync(assets+'/qa_qualification.js','utf8'),context);"
        "const controls = vm.runInContext",
    )
    script = script.replace(
        "  append(...items) { this.children.push(...items); }",
        "  set disabled(value) {this._disabled=!!value;"
        "if(value && typeof document!=='undefined' && document.activeElement===this)"
        "document.activeElement=new Element('body');}"
        "get disabled(){return this._disabled;}\n"
        "  append(...items) { this.children.push(...items); }",
    )
    script = script.replace("const document = {", "var document = {")
    script = script.replace("(async()=>{", SETUP + "\n(async()=>{" + CASES, 1)
    result = subprocess.run(
        [node, "-", str(ASSETS), scenario],
        input=script,
        text=True,
        capture_output=True,
        encoding="utf-8",
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr


SETUP = r"""
const report=data.qualification_report,token='p'.repeat(64),receiptToken='r'.repeat(64),
 changeToken='c'.repeat(64);
function target(name,verdict='unreviewed',kind=null){return {image_id:name,
 source_path:name+'.png',sha256:name.repeat(64),verdict,reviewer_kind:kind}}
function receipt(id='receipt-current',extra={}){return {id,path:'/fixture/'+id,
 receipt_run_sha256:id+'-run',
 receipt_result_sha256:id+'-result',status:'failed',exact_export:true,current_pin:true,
 integrity:true,
 completed_at:'2026-11-14T00:00:00Z',
 artifacts:{'result.json':'trainer-receipt/'+id+'/result.json',
 'loader.log':'trainer-receipt/'+id+'/loader.log'},
 result:{qualified:false,error:'generated import failed',release:'fixture',revision:'v1',
 splits:{}},...extra}}
function changes(identity='inspection-1',offset=0,next=null){return {report:'/fixture/report',
 report_sha256:report.sha256,
 inspection_sha256:identity,state:'changed',snapshot_revision:1,current_revision:3,
 net_change_count:1,history_delta_count:2,
 counts:{images:1,pairs:0,outside_report:0},differences:[{kind:'images',
 identity:{source_path:'a.png'},
 report_membership:'in_report',inventory_compatible:true,changes:[{field:'caption',
 before_present:false,after_present:true,after:'assistant fixture'}]}],
 offset,next_offset:next,filtered_count:1}}
function summary(){return {report,pilot:{status:'ready',token,assessment_revision:1,
 assessment_sha256:'assessment-1',
 summary:assessment().summary,counts:{unassessed:2,needs_attention:2},
 queues:{unassessed:[target('a'),target('b','unreviewed','assistant')],
 needs_attention:[target('c','needs_changes','human'),target('d','rejected','unknown')]}},
 receipt:{status:'ready',token:receiptToken,training_status:'failed',export:'/fixture/export',
 export_run_sha256:'export-1',
 export_manifest_sha256:'manifest-1',pin:{revision:'v1'},current:receipt(),failed:receipt()},
 changes:{status:'ready',token:changeToken,...changes()}}}
function training(items=[receipt()]){return {status:'failed',receipts:items,
 latest_receipt:items[0]?.id||null,
 verification:{images:5,groups:5},pilot_assessment:{...assessment().summary,
 reviewer_kinds:{human:1,assistant:2,unknown:1},human_accepted:false},
 export:'/fixture/export',export_run_sha256:'export-1',pin:{release:'fixture',revision:'v1',
 requirements_sha256:'deps'},
 receipt_root:'/fixture/receipts',checked_at:'now',discovery_errors:[],
 commands:{powershell:'not executed'}}}
function resolvedPilot(queue='unassessed',images=summary().pilot.queues[queue]){return {report,
 target:'pilot',token,queue,images,assessment_revision:1,assessment_sha256:'assessment-1'}}
function resolvedReceipt(item=receipt(),items=[item]){return {report,target:'receipt',
 token:receiptToken,receipt:item,training:training(items)}}
function resolvedChanges(result=changes()){return {report,target:'changes',token:changeToken,
 changes:result}}
function currentImage(){return vm.runInContext('matched[current]?.id',context)}
function queueIds(){return vm.runInContext('matched.map(e=>e.id).join(",")',context)}
function fire(name){document.dispatchEvent({type:name});}
async function settledForms(id=currentImage()){
 const reviewRequest=requests.find(r=>r.path==='api/review/'+id);
 if(reviewRequest)take('api/review/'+id).resolve(review());
 const assessmentRequest=requests.find(r=>r.path==='api/assessment');
 if(assessmentRequest)take('api/assessment').resolve(assessment());
 await turn();
}
async function start(){await initial();take('api/qualification').resolve(summary());await turn();}
async function pilot(queue='unassessed',response=resolvedPilot(queue)){
 const p=$(queue==='unassessed'?'pilotUnassessed':'pilotAttention').click();
 const r=take('api/qualification?');r.resolve(response);await p;return r;
}
function assertReads(){assert.ok(requests.every(r=>!r.options.method||r.options.method==='GET'))}
"""

CASES = r"""
 if(scenario==='static'){
  assert.equal(requests.length,0);assert.equal($('pilotQualificationActions').hidden,true);
  assert.equal($('snapshotQualificationActions').hidden,true);return;
 }
 await start();
 const selected=currentImage();
 if(scenario==='pilot_filters'){
  $('search').value='c.png';$('search').oninput();await settledForms('c');
 assert.equal(currentImage(),'c');
  await pilot();assert.equal(queueIds(),'a,b');assert.equal(currentImage(),'a');
  assert.equal($('search').value,'c.png');assert.equal($('search').disabled,true);
  assert.equal($('qualificationQueueNotice').hidden,false);assert.equal(document.activeElement,
 $('path'));
  assert.match($('qualificationQueueTitle').textContent,/Assessment revision 1/);
  await settledForms();$('clearQualificationQueue').click();assert.equal(currentImage(),'c');
  assert.equal(queueIds(),'c');assert.equal($('search').value,'c.png');
  assert.equal($('qualificationQueueNotice').hidden,true);assertReads();return;
 }
 if(scenario==='pilot_next'){
  await pilot();await settledForms();const p=$('next').click(),r=take('api/qualification?');
  assert.equal(new URL('http://fixture/'+r.path).searchParams.get('token'),token);
  r.resolve(resolvedPilot());await p;assert.equal(currentImage(),'b');assert.equal(queueIds(),
 'a,b');
  await settledForms();const back=$('queue').children[0].click();
 take('api/qualification?').resolve(resolvedPilot());
  await back;assert.equal(currentImage(),'a');assertReads();return;
 }
 if(['pilot_identity','pilot_missing','pilot_empty','pilot_revision','pilot_token',
 'pilot_membership','pilot_duplicate'].includes(scenario)){
  let response=resolvedPilot();
  if(scenario==='pilot_identity')response.images[0].sha256='different';
  if(scenario==='pilot_missing')response.images=[target('missing')];
  if(scenario==='pilot_empty')response.images=[];
  if(scenario==='pilot_revision')response.assessment_revision=2;
  if(scenario==='pilot_token')response.token='different';
  if(scenario==='pilot_membership')vm.runInContext('data.entries[0].pilot=false',context);
  if(scenario==='pilot_duplicate')response.images.push(response.images[0]);
  const before=queueIds();await pilot('unassessed',response);assert.equal(currentImage(),
 selected);assert.equal(queueIds(),before);
  assert.equal($('qualificationQueueNotice').hidden,true);
 assert.ok($('qualificationStatus').textContent);
  assert.equal(document.activeElement,$('qualificationStatus'));assertReads();return;
 }
 if(scenario==='pilot_reassessment'){
  await pilot();await settledForms();
 vm.runInContext('showProgress({...assessment.summary,revision:2})',context);
  assert.equal($('next').disabled,true);assert.match($('qualificationQueueTitle').textContent,
 /Changed or unavailable/);
  assert.equal(currentImage(),'a');assert.equal($('clearQualificationQueue').disabled,false);
  const refreshed=$('refreshPilotQualification').click();const next=summary();
 next.pilot.token='new-token';next.pilot.assessment_revision=2;
  next.pilot.counts.unassessed=1;next.pilot.queues.unassessed=[target('b')];
 take('api/qualification').resolve(next);await refreshed;
  assert.equal(currentImage(),'a');assert.equal($('next').disabled,true);
 assert.match($('pilotUnassessed').textContent,/\(1\)/);return;
 }
 if(scenario==='dirty'||scenario==='busy'){
  if(scenario==='dirty'){dirtyReview();dirtyAssessment();}
  else vm.runInContext('reviewBusy=true;lockNavigation()',context);
  const count=requests.length;await $('pilotUnassessed').onclick();
 await $('qualificationCurrentReceipt').onclick();await $('qualificationChanges').onclick();
  assert.equal(requests.length,count);assert.equal(currentImage(),selected);
  if(scenario==='dirty'){assert.equal($('editCaption').value,'unsaved caption');
 assert.equal($('assessmentNotes').value,'unsaved assessment');}
  return;
 }
 if(['late_edit','late_focus','late_pane'].includes(scenario)){
  const p=$('pilotAttention').click(),r=take('api/qualification?');
  if(scenario==='late_edit')dirtyReview();
  if(scenario==='late_focus'){$('editReason').focus();fire('focusin');}
  if(scenario==='late_pane'){$('contentTab').click();fire('click');}
  r.resolve(resolvedPilot('needs_attention'));await p;assert.equal(currentImage(),selected);
  assert.equal($('qualificationQueueNotice').hidden,true);
  if(scenario==='late_focus')assert.equal(document.activeElement,$('editReason'));
  if(scenario==='late_edit')assert.equal($('editCaption').value,'unsaved caption');return;
 }
 if(scenario==='refresh_race'){
  const nav=$('pilotUnassessed').click(),old=take('api/qualification?');
  const fresh=$('refreshPilotQualification').onclick(),req=take('api/qualification');
  req.resolve(summary());await fresh;old.resolve(resolvedPilot());await nav;
  assert.equal($('qualificationQueueNotice').hidden,true);assert.equal(currentImage(),selected);
 return;
 }
 if(scenario==='refresh_focus'||scenario==='refresh_later_focus'){
  $('refreshPilotQualification').focus();const p=$('refreshPilotQualification').click();
  assert.equal(document.activeElement,$('qualificationStatus'));
  if(scenario==='refresh_later_focus'){$('editReason').focus();fire('focusin');}
  take('api/qualification').resolve(summary());await p;
  const focused=scenario==='refresh_focus'?'qualificationStatus':'editReason';
  assert.equal(document.activeElement,$(focused));return;
 }
 if(scenario==='summary_refresh_dirty'||scenario==='summary_refresh_busy'){
  vm.runInContext('showProgress({...assessment.summary,human_accepted:true},false)',context);
  if(scenario==='summary_refresh_dirty')dirtyAssessment();
  else vm.runInContext('conclusionBusy=true;lockNavigation()',context);
  $('conclusionNotes').value='retained conclusion';$('conclusion').value='accepted';
  const revision=vm.runInContext('conclusionRevision',context);
  const p=$('refreshPilotQualification').click(),s=summary();
  s.pilot.assessment_revision=2;
  s.pilot.summary={...assessment(2).summary,human_accepted:false};
  take('api/qualification').resolve(s);await p;
  assert.match($('pilotHumanAcceptance').textContent,/not established/);
  assert.match($('trainingPilotProgress').textContent,/not established/);
  assert.equal($('conclusionNotes').value,'retained conclusion');
  assert.equal($('conclusion').value,'accepted');
  assert.equal(vm.runInContext('conclusionRevision',context),revision);
  vm.runInContext('showProgress({...assessment.summary,human_accepted:true},false)',context);
  assert.match($('pilotHumanAcceptance').textContent,/not established/);return;
 }
 if(scenario==='summary_late'){
  const p=$('refreshPilotQualification').click(),r=take('api/qualification');
  vm.runInContext('showProgress({...assessment.summary,revision:4,human_accepted:false},false)',context);
  r.resolve(summary());await p;assert.equal($('pilotUnassessed').disabled,true);
  assert.match($('pilotQualificationContext').textContent,/newer assessment/);
  assert.match($('pilotHumanAcceptance').textContent,/not established/);
  assert.equal($('qualificationCurrentReceipt').disabled,false);return;
 }
 if(scenario==='summary_failure'){
  vm.runInContext('showProgress({...assessment.summary,human_accepted:true},false)',context);
  $('conclusionNotes').value='preserved value';
  const p=$('refreshPilotQualification').click();
  take('api/qualification').reject(new Error('read unavailable'));await p;
  assert.match($('pilotHumanAcceptance').textContent,/cannot be established/);
  assert.equal($('trainingPilot').textContent,'Pilot assessment unavailable');
  assert.equal($('conclusionNotes').value,'preserved value');return;
 }
 if(scenario==='unavailable'||scenario==='wrong_report'){
  const p=$('refreshPilotQualification').click(),result=summary();
  if(scenario==='wrong_report')result.report={path:'/other/report',sha256:report.sha256};
  else result.pilot={status:'unavailable',error:'corrupt assessment'};
  take('api/qualification').resolve(result);await p;
  assert.equal($('pilotUnassessed').disabled,true);
  if(scenario==='unavailable'){assert.equal($('qualificationCurrentReceipt').disabled,false);
 assert.match($('pilotQualificationContext').textContent,/corrupt/);}
  else assert.match($('qualificationStatus').textContent,/another report/);return;
 }
 if(scenario.startsWith('receipt_')){
  let response=resolvedReceipt();let oldRead=null;
  if(scenario==='receipt_old_load'){$('trainingTab').click();oldRead=take('api/training');}
  if(scenario==='receipt_missing')response.training.receipts=[];
  if(scenario==='receipt_replaced')response.training.receipts=[receipt('receipt-current',
 {receipt_run_sha256:'replacement'})];
  if(scenario==='receipt_historical'){
   const p=$('refreshPilotQualification').click(),s=summary();
   s.receipt.failed=receipt('old-failure',{current_pin:false,status:'other_pin'});
 take('api/qualification').resolve(s);await p;
   response=resolvedReceipt(s.receipt.failed,[receipt(),s.receipt.failed]);
  }
  if(scenario==='receipt_pilot_unavailable'){response.training.pilot_assessment=null;
 response.training.pilot_assessment_error='Assessment unavailable';}
  const button=scenario==='receipt_historical'?
   'qualificationFailedReceipt':'qualificationCurrentReceipt';
  const p=$(button).click();
  const r=take('api/qualification?');
  if(scenario==='receipt_stale')r.resolve({error:'Receipt changed'},false);
 else r.resolve(response);await p;
  if(['receipt_missing','receipt_replaced','receipt_stale'].includes(scenario)){
   assert.equal($('receiptDetail').hidden,true);assert.ok($('qualificationStatus').textContent);
 assert.equal(currentImage(),selected);
  }else{
   assert.equal($('receiptSelect').value,response.receipt.id);
 assert.equal(document.activeElement,$('receiptHeading'));
   assert.equal($('trainingPane').hidden,false);assert.equal($('receiptDetail').hidden,false);
   assert.equal($('receiptLinks').children[0].href,response.receipt.artifacts['result.json']);
   assert.match($('trainingPilotProgress').textContent,
 /Human acceptance (not established|is not established)/);
   if(scenario==='receipt_historical')assert.match($('receiptMessage').textContent,
 /generated import failed|Historical/);
   if(scenario==='receipt_pilot_unavailable'){
    assert.equal($('trainingPilot').textContent,'Pilot assessment unavailable');
    assert.match($('pilotHumanAcceptance').textContent,/cannot be established/);
    assert.equal($('pilotUnassessed').disabled,true);
   }
   if(oldRead){oldRead.resolve(training([receipt('wrong-receipt')]));await turn();
 assert.equal($('receiptSelect').value,'receipt-current');}
  }assertReads();return;
 }
 if(scenario.startsWith('changes_')){
  $('publicationCaptions').value='unsaved draft path';$('publicationForm').oninput();
  let old=null;if(scenario==='changes_old_load'){$('publishTab').click();
 old=take('api/review-changes');
   take('api/pairs').resolve(queue());take('api/publication').resolve({status:'idle',
 message:'idle',outputs:{}});await turn();}
  const p=$('qualificationChanges').click(),r=take('api/qualification?');
  r.resolve(resolvedChanges(changes(scenario==='changes_stale'?'different':'inspection-1',0,
 scenario==='changes_paging_drift'?20:null)));await p;
  if(scenario==='changes_stale'){assert.ok($('qualificationStatus').textContent);return;}
  assert.equal($('publishPane').hidden,false);assert.equal(document.activeElement,
 $('reviewChangesHeading'));
  assert.equal($('publicationCaptions').value,'unsaved draft path');
 assert.match($('reviewChangesRevision').textContent,/Inspected current revision 3/);
  if(old){old.resolve(changes('obsolete'));await turn();
 assert.match($('reviewChangesRevision').textContent,/revision 3/);}
  if(scenario==='changes_paging_drift'){
   const next=$('reviewChangesNext').click();
 take('api/review-changes').resolve(changes('new-inspection',20));await next;
   assert.match($('reviewChangesStatus').textContent,/stale/);
 assert.equal($('reviewChangesList').children.length,0);
   assert.ok(!requests.some(r=>r.path.startsWith('api/review-changes')),'No fallback read');
   const refresh=$('refreshReviewChanges').click();
 take('api/review-changes').resolve(changes('new-inspection'));await refresh;
   assert.equal($('reviewChangesList').children.length,1);
  }assertReads();return;
 }
 throw new Error('unknown qualification scenario '+scenario);
"""
