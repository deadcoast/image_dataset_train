"""Saved distribution presentation and exact navigation in complete reviewer controllers."""

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from test_reviewer_recovery_ui import HARNESS as REVIEWER_HARNESS

from image_dataset_train.qa import render_qa
from image_dataset_train.qa_distributions import build_distributions, caption_observation

ASSETS = Path(__file__).parents[1] / "src/image_dataset_train"
STATIC = {
    "summary",
    "populations",
    "empty",
    "empty_population",
    "bins",
    "limits",
    "escaping",
    "export_basis",
    "legacy",
    "future",
    "malformed",
    "static_navigation",
    "static_empty_caption",
}


def _fixture(scenario):
    entries = []
    specs = [
        ("a.png", 32, 64, "short caption", "include", "train", True),
        ("b.png", 512, 256, "", "include", "validation", True),
        ("c.png", 4096, 128, "文🙂 e\u0301 " * 600, "include", "train", False),
        ("d.png", None, None, None, "include", "train", False),
        ("e.png", 0, 12, "invalid\0text", "exclude", "unassigned", False),
        ("f.png", 128, 192, "unreviewed caption", "unreviewed", "unassigned", True),
        ("g.png", 100, 100, "alias caption", "include", "train", False),
        (
            "h-<script>literal</script>.png",
            3000,
            100,
            "literal <script> caption",
            "include",
            "train",
            False,
        ),
        ("i.png", 1024, 1, "one word", "include", "validation", True),
    ]
    for index, (path, width, height, caption, decision, split, pilot) in enumerate(specs):
        sha = hashlib.sha256(str(0 if index == 6 else index).encode()).hexdigest()
        identifier = hashlib.sha256(f"0\0{path}\0{sha}".encode()).hexdigest()
        candidate = " ".join(caption.split()) if isinstance(caption, str) else caption
        observation = caption_observation(candidate, "missing" if caption is None else "sidecar")
        saved_caption = candidate if observation["state"] in {"available", "known_empty"} else ""
        entries.append(
            {
                "id": identifier,
                "source_path": path,
                "sha256": sha,
                "group_id": "group-" + identifier,
                "decision": decision,
                "split": split,
                "pilot": pilot,
                "width": width,
                "height": height,
                "caption": saved_caption,
                "caption_origin": observation["origin"],
                "caption_characters": len(saved_caption),
                "caption_words": len(saved_caption.split()),
                "caption_observation": observation,
                "labels": ["keep"] if index == 0 else [],
                "labels_reviewed": True,
                "subset": None,
                "subset_reviewed": True,
                "findings": [],
                "errors": [],
                "preview": "previews/" + identifier + ".jpg",
                "image_uri": "file:///fixture/" + path,
                "review_commands": {"powershell": "fixture"},
            }
        )
    if scenario == "empty":
        entries = []
    if scenario == "known_empty_origin":
        entries[1]["caption_origin"] = "missing"
    if scenario == "empty_population":
        for entry in entries:
            if entry["split"] == "validation":
                entry["split"] = "train"
    distributions = build_distributions(
        entries,
        input_kind="export" if scenario == "export_basis" else "groups",
        input_run_id="selected-input-007",
        input_run_sha256="7" * 64,
    )
    if scenario == "future":
        distributions["schema_version"] = 91
    if scenario == "malformed":
        del distributions["populations"]["included"]["metrics"]["aspect_ratio"]
    return {
        "entries": entries,
        "distributions": None if scenario == "legacy" else distributions,
        "session": scenario not in STATIC,
    }


@pytest.mark.parametrize("historical", [False, True])
def test_distribution_asset_is_inlined_for_new_and_historical_reports(historical):
    fixture = _fixture("legacy" if historical else "summary")
    summary = {"images": len(fixture["entries"])}
    if not historical:
        summary["distributions"] = fixture["distributions"]
    data = {"summary": summary, "entries": fixture["entries"], "coverage": {"strata": []}}
    before = json.dumps(data, sort_keys=True)
    page = render_qa(data)
    assert 'id="distributionSection"' in page
    assert "function createDistributionNavigation()" in page
    assert "function renderDistributions()" in page
    assert page.index("function renderContent()") < page.index("function renderDistributions()")
    assert "<script>literal</script>" not in page
    assert json.dumps(data, sort_keys=True) == before


@pytest.mark.parametrize(
    "scenario",
    [
        "summary",
        "populations",
        "empty",
        "empty_population",
        "bins",
        "limits",
        "escaping",
        "export_basis",
        "legacy",
        "future",
        "malformed",
        "static_navigation",
        "static_empty_caption",
        "filtered_navigation",
        "ordered_keyboard",
        "preferences",
        "preference_guard",
        "population_switch",
        "return_guard",
        "identity_missing",
        "identity_path",
        "identity_hash",
        "identity_duplicate",
        "example_duplicate",
        "dirty_correction",
        "dirty_assessment",
        "dirty_conclusion",
        "dirty_workflow",
        "busy_review",
        "busy_assessment",
        "busy_conclusion",
        "busy_workflow",
        "busy_route",
        "qualification_restore",
        "qualification_stale",
        "qualification_replace",
        "qualification_late",
        "known_empty_caption",
        "known_empty_origin",
        "unavailable_caption",
        "invalid_caption",
        "legacy_caption",
    ],
)
def test_distributions_in_complete_shipped_controllers(scenario):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for complete distribution controller checks")
    result = subprocess.run(
        [node, "-", str(ASSETS), scenario],
        input=HARNESS.replace("__DISTRIBUTION_FIXTURE__", json.dumps(_fixture(scenario))),
        text=True,
        capture_output=True,
        encoding="utf-8",
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout) == {"scenario": scenario, "status": "passed"}


HARNESS = (
    REVIEWER_HARNESS.split("(async()=>{")[0]
    .replace(
        "$('data').textContent = JSON.stringify(data);",
        r"""
const fixture=__DISTRIBUTION_FIXTURE__;
data.entries=fixture.entries;data.session=fixture.session;
data.summary.images=data.entries.length;data.summary.pilot_images=data.entries.filter(e=>e.pilot).length;
if(fixture.distributions)data.summary.distributions=fixture.distributions;
data.qualification_report={path:'/fixture/report',sha256:'f'.repeat(64)};
const filtersBefore={finding:'',label:'',subset:'',split:'',decision:'',search:'',
 pilot:false,group:''};
const browsing={schema_version:1,report_id:'f'.repeat(64),revision:0,
 last:{filters:filtersBefore,image_id:data.entries[0]?.id||null,position:0,
 pair:{decision:'unreviewed',offset:0,pair_id:null}},views:[]};
data.browsing={report_id:browsing.report_id,state:browsing,error:null};
const storageWrites=[];
$('data').textContent = JSON.stringify(data);""",
    )
    .replace(
        "document,console,URL,URLSearchParams,Map,Promise,",
        "document,console,URL,URLSearchParams,Map,Promise,TextEncoder,\n"
        "localStorage:{getItem:()=>JSON.stringify(browsing),setItem:(...args)=>storageWrites.push(args)},",
    )
    .replace(
        "vm.runInContext(fs.readFileSync(assets+'/qa_pair_inspection.js','utf8'),context);",
        """
vm.runInContext(fs.readFileSync(assets+'/qa_content.js','utf8'),context);
vm.runInContext(fs.readFileSync(assets+'/qa_distributions.js','utf8'),context);
vm.runInContext(fs.readFileSync(assets+'/qa_pair_inspection.js','utf8'),context);""",
    )
    .replace(
        "const controls = vm.runInContext",
        """
vm.runInContext(fs.readFileSync(assets+'/qa_training.js','utf8'),context);
vm.runInContext(fs.readFileSync(assets+'/qa_qualification.js','utf8'),context);
const controls = vm.runInContext""",
    )
    + r"""
const run=code=>vm.runInContext(code,context), token='p'.repeat(64);
const id=index=>data.entries[index].id;
const currentImage=()=>run('matched[current]?.id');
const queueIds=()=>run('matched.map(entry=>entry.id).join(",")');
const preferences=()=>run('JSON.stringify(browsingPreferences.initial())');
const button=(metric='short_side',order='largest',index=0)=>
 $('distributionMetricDetails').querySelectorAll('button')
 .filter(item=>item.dataset.metric===metric&&item.dataset.order===order)[index];
const rows=element=>element.children.map(row=>row.children.map(cell=>cell.textContent));
const summaryRows=()=>rows($('distributionMetrics'));
function qualification(){return {report:data.qualification_report,
 pilot:{status:'ready',token,assessment_revision:1,summary:assessment().summary,
 counts:{unassessed:2,needs_attention:1}},
 receipt:{status:'unavailable',error:'No fixture receipt'},
 changes:{status:'unavailable',error:'No fixture changes'}};}
function pilotResult(queue='unassessed') {return {
 report:data.qualification_report,target:'pilot',token,queue,
 assessment_revision:1,images:(queue==='unassessed'?[data.entries[0],data.entries[1]]:[data.entries[8]])
 .map(entry=>({image_id:entry.id,source_path:entry.source_path,sha256:entry.sha256}))};}
async function forms(){
 const path='api/review/'+currentImage();
 if(requests.some(r=>r.path===path))take(path).resolve(review());
 if(requests.some(r=>r.path==='api/assessment'))take('api/assessment').resolve(assessment());
 await turn();
}
async function start(){if(data.session){
 await forms();take('api/qualification').resolve(qualification());await turn();}}
async function pilot(queue='unassessed'){
 const result=$(queue==='unassessed'?'pilotUnassessed':'pilotAttention').click();
 take('api/qualification?').resolve(pilotResult(queue));await result;await forms();
}
async function ordinaryFilter(){
 $('label').value='keep';$('label').onchange();await forms();
 assert.equal(queueIds(),id(0));
}
async function openExample(metric='short_side',order='largest',index=0){
 const selected=button(metric,order,index);assert.ok(selected);selected.click();
 await forms();return selected;
}
function assertNoWrites(){assert.equal(storageWrites.length,0);
 assert.ok(requests.every(r=>!r.options.method||r.options.method==='GET'));
}
(async()=>{
 await start();const documentBefore=run('JSON.stringify(data.summary)');
 if(['legacy','future','malformed'].includes(scenario)){
  assert.equal($('distributionDetails').hidden,true);assert.equal($('distributionUnavailable').hidden,false);
  assert.equal($('distributionPopulation').disabled,true);
  assert.match($('distributionUnavailable').textContent,/not been recomputed/);
  assert.equal($('distributionMetricDetails').querySelectorAll('button').length,0);assertNoWrites();
 }else{
  assert.equal($('distributionDetails').hidden,false);assert.equal($('distributionUnavailable').hidden,true);
  assert.equal(summaryRows().length,6);
  assert.match($('distributionIdentity').textContent,/selected-input-007.*7777777777777777/);
  assert.match($('distributionCoverage').textContent,
   /occurrences.*overlap.*not additive.*not metric denominators/);
  assert.match($('distributionDefinitions').textContent,
   /Middle sorted value.*ceil\(0.95.*Unicode code points.*not tokens/);
 }
 if(scenario==='summary'){
  assert.deepEqual(summaryRows()[0].slice(1,4),['6 / 7','1 / 0','Not applicable']);
  assert.deepEqual(summaryRows()[4].slice(1,4),['6 / 7','1 / 0',1]);
  assert.equal(summaryRows()[4][4],'0');
  assert.match($('distributionBasis').textContent,/source-display.*before QA thumbnail/);
 }
 if(scenario==='populations'){
  const expected={snapshot:9,included:7,train:5,validation:2,pilot:4};
  for(const [key,count] of Object.entries(expected)){
   $('distributionPopulation').value=key;$('distributionPopulation').onchange();
   assert.match($('distributionCoverage').textContent,new RegExp(': '+count+' occurrences'));
   assert.ok(summaryRows().every(row=>row[1].endsWith('/ '+count)));
  }
 }
 if(['empty','empty_population'].includes(scenario)){
  if(scenario==='empty_population'){$('distributionPopulation').value='validation';$('distributionPopulation').onchange();}
  assert.ok(summaryRows().every(row=>
   row[1]==='0 / 0'&&row.slice(4).every(value=>value==='Unavailable')));
  assert.equal($('distributionMetricDetails').querySelectorAll('button').length,0);
 }
 if(scenario==='bins'){
  const sections=$('distributionMetricDetails').children;
  for(const section of sections){
   const actual=rows(section.querySelectorAll('tbody')[0]);
   const metric=fixture.distributions.populations.included.metrics[section.dataset.metric];
   assert.deepEqual(actual,metric.bins.map(bin=>[bin.label,bin.count]));
   assert.equal(actual.reduce((sum,row)=>sum+row[1],0),metric.available);
  }
 }
 if(scenario==='limits'){
  const section=$('distributionMetricDetails').children[0];
  assert.deepEqual(section.querySelectorAll('h3').map(item=>item.textContent),
   ['Smallest: 5 of 6 available','Largest: 5 of 6 available']);
  assert.match(section.children.at(-1).textContent,
   /At most 5.*not an exhaustive.*not statistical defects/);
 }
 if(scenario==='escaping'){
  const escaped=$('distributionMetricDetails').querySelectorAll('button')
   .find(item=>item.textContent.includes('<script>'));
  assert.ok(escaped);assert.equal(escaped.children.length,0);assert.equal($('distributionMetricDetails').querySelectorAll('script').length,0);
 }
 if(scenario==='export_basis'){
  assert.match($('distributionIdentity').textContent,/Published export/);
  assert.match($('distributionBasis').textContent,/published-image/);
  assert.doesNotMatch($('distributionBasis').textContent,/source-display/);
 }
 if(['filtered_navigation','static_navigation','preferences','preference_guard','ordered_keyboard',
  'population_switch','return_guard'].includes(scenario)){
  await ordinaryFilter();const before=preferences();
  const filters=run('JSON.stringify(imageBrowsingFilters())');
  const selected=await openExample();
  const examples=fixture.distributions.populations.included.metrics.short_side.examples.largest;
  assert.equal(currentImage(),selected.dataset.imageId);assert.notEqual(currentImage(),id(0));
  assert.equal(queueIds(),examples.map(example=>example.image_id).join(','));
  assert.equal(document.activeElement,$('path'));assert.equal($('distributionQueueNotice').hidden,false);
  assert.equal($('label').disabled,true);assert.equal($('reset').disabled,true);
  assert.equal(preferences(),before);assert.equal(run('JSON.stringify(imageBrowsingFilters())'),filters);
  if(scenario==='preference_guard'){
   run('browsingPreferences.locks()');assert.equal($('saveBrowsingView').disabled,true);
   $('browsingViewName').value='Do not save this queue';$('saveBrowsingView').onclick();
   $('reloadBrowsing').onclick();assert.equal(preferences(),before);
   assert.ok(requests.every(request=>request.path!=='api/browsing-preferences'));
  }
  if(scenario==='ordered_keyboard'){
   document.activeElement=$('path');
   document.dispatchEvent({type:'keydown',key:'ArrowRight'});await forms();
   assert.equal(currentImage(),examples[1].image_id);
   document.activeElement=$('path');
   document.dispatchEvent({type:'keydown',key:'ArrowLeft'});await forms();
   assert.equal(currentImage(),examples[0].image_id);
  }
  if(scenario==='population_switch'){
   $('contentTab').click();$('distributionPopulation').value='snapshot';
   $('distributionPopulation').onchange();
   await openExample('long_side','largest');assert.equal(preferences(),before);
  }
  if(scenario==='return_guard'){
   dirtyReview();const selectedID=currentImage();$('clearDistributionQueue').onclick();
   assert.equal(currentImage(),selectedID);assert.equal($('clearDistributionQueue').disabled,true);
   assert.equal($('editCaption').value,'unsaved caption');
   run('correctionDirty=false;lockNavigation()');
  }
  $('clearDistributionQueue').click();await forms();
  assert.equal(currentImage(),id(0));assert.equal(queueIds(),id(0));
  assert.equal($('distributionQueueNotice').hidden,true);
  assert.equal($('label').value,'keep');assert.equal(preferences(),before);
  assert.equal(document.activeElement,$('position'));assertNoWrites();
 }
 if(scenario.startsWith('identity_')||scenario==='example_duplicate'){
  const selected=button(),before=currentImage(),queue=queueIds(),saved=preferences();
  const expression='data.summary.distributions.populations.included.metrics.'+
   'short_side.examples.largest';
  if(scenario==='identity_missing')run(expression+'[0].image_id="absent"');
  if(scenario==='identity_path')run(expression+'[0].source_path="wrong.png"');
  if(scenario==='identity_hash')run(expression+'[0].sha256="0".repeat(64)');
  if(scenario==='identity_duplicate')run('data.entries.push({...data.entries.find(e=>e.id==='+
   JSON.stringify(selected.dataset.imageId)+')})');
  if(scenario==='example_duplicate')run(expression+'[1]={...'+expression+'[0]}');
  selected.onclick();assert.equal(currentImage(),before);assert.equal(queueIds(),queue);assert.equal(preferences(),saved);
  assert.equal($('distributionQueueNotice').hidden,true);
  assert.match($('distributionStatus').textContent,/invalid image identities|unavailable/);
  assert.equal(document.activeElement,$('distributionStatus'));assertNoWrites();
 }
 if(scenario.startsWith('dirty_')||scenario.startsWith('busy_')){
  const selected=button(),before=currentImage(),saved=preferences();
  if(scenario==='dirty_correction')dirtyReview();
  else if(scenario==='dirty_assessment'){
   $('assessmentNotes').value='unsaved';$('assessmentForm').oninput();}
  else if(scenario==='dirty_conclusion'){
   $('conclusionNotes').value='unsaved';$('conclusionForm').oninput();}
  else if(scenario==='busy_route')run('qualificationRoutes={blocked:()=>true};lockNavigation()');
  else{const field={dirty_workflow:'workflowDirty',busy_review:'reviewBusy',
    busy_assessment:'assessmentBusy',
    busy_conclusion:'conclusionBusy',busy_workflow:'workflowBusy'}[scenario];run(field+'=true;lockNavigation()');}
  assert.equal(selected.disabled,true);assert.equal($('distributionPopulation').disabled,true);
  selected.onclick();assert.equal(currentImage(),before);assert.equal(preferences(),saved);
  assert.equal($('distributionQueueNotice').hidden,true);assertNoWrites();
 }
 if(['qualification_restore','qualification_stale','qualification_replace'].includes(scenario)){
  await ordinaryFilter();const saved=preferences();await pilot();
  const next=$('next').click();take('api/qualification?').resolve(pilotResult());
  await next;await forms();
  assert.equal(currentImage(),id(1));await openExample();
  assert.equal($('qualificationQueueNotice').hidden,true);assert.equal($('distributionQueueNotice').hidden,false);
  if(scenario==='qualification_replace'){
   await pilot('needs_attention');assert.equal(currentImage(),id(8));
   assert.equal($('distributionQueueNotice').hidden,true);
   $('clearQualificationQueue').click();await forms();
   assert.equal(currentImage(),id(0));assert.equal(preferences(),saved);
  }else{
   if(scenario==='qualification_stale')run('qualificationNavigation.assessmentChanged(2)');
   $('clearDistributionQueue').click();await forms();assert.equal(currentImage(),id(1));
   assert.equal(queueIds(),[id(0),id(1)].join(','));assert.equal($('qualificationQueueNotice').hidden,false);
   if(scenario==='qualification_stale'){
    assert.equal($('previous').disabled,true);
    assert.match($('qualificationQueueTitle').textContent,/Changed or unavailable/);
   }else{const previous=$('previous').click();take('api/qualification?').resolve(pilotResult());
    await previous;await forms();assert.equal(currentImage(),id(0));}
   assert.equal(preferences(),saved);
  }
  assertNoWrites();
 }
 if(scenario==='qualification_late'){
  const pending=$('pilotAttention').click(),request=take('api/qualification?');
  const selected=await openExample();request.resolve(pilotResult('needs_attention'));await pending;
  assert.equal(currentImage(),selected.dataset.imageId);assert.equal($('distributionQueueNotice').hidden,false);
  assert.equal($('qualificationQueueNotice').hidden,true);assert.match($('qualificationStatus').textContent,/cancelled/);assertNoWrites();
 }
 if(['known_empty_caption','known_empty_origin','static_empty_caption','unavailable_caption',
  'invalid_caption','legacy_caption'].includes(scenario)){
  const index=scenario==='unavailable_caption'?3:scenario==='invalid_caption'?4:1;
  if(scenario==='legacy_caption')run('delete data.entries[1].caption_observation');
  run('apply('+JSON.stringify(id(index))+')');await forms();
  const note=$('captionMeta').textContent;
  if(scenario==='known_empty_origin')assert.match(note,/^sidecar · 0 characters/);
  if(scenario==='unavailable_caption'||scenario==='invalid_caption'){
   assert.match(note,/measurements (unavailable|invalid); not counted as zero/);
   assert.doesNotMatch(note,/0 characters/);
  }else{assert.match(note,/0 characters.*0 words/);
   if(scenario==='legacy_caption')assert.doesNotMatch(note,/Observed empty/);
   else assert.match(note,/Observed empty.*not a valid training caption/);}
 }
 if(!scenario.startsWith('identity_')&&scenario!=='example_duplicate')
  assert.equal(run('JSON.stringify(data.summary)'),documentBefore);
 assertNoWrites();console.log(JSON.stringify({scenario,status:'passed'}));
})().catch(error=>{console.error(error.stack||error);process.exit(1);});
"""
)
