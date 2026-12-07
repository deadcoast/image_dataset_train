"""Exercise relationship witnesses through the complete live reviewer controllers."""

import shutil
import subprocess
from pathlib import Path

import pytest
from test_pair_keyboard_ui import HARNESS as PAIR_HARNESS

ASSETS = Path(__file__).parents[1] / "src/image_dataset_train"


@pytest.mark.parametrize(
    "scenario",
    [
        "structured_render",
        "exact_alias",
        "inspect_saved",
        "inspect_failure_retry",
        "identity_mismatch",
        "changed_revision",
        "invalid_witness",
        "stale_revision",
        "wrong_attempt",
        "wrong_reason",
        "wrong_evaluation_set",
        "extra_editable",
        "broken_chain",
        "attempt_as_saved",
        "reason_normalization",
        "draft_change",
        "successful_retry",
        "generic_error",
        "busy_actions",
        "stale_action",
        "literal_paths",
    ],
)
def test_pair_conflict_controller(scenario):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is needed to exercise browser controllers")
    result = subprocess.run(
        [node, "-", str(ASSETS), scenario],
        input=HARNESS,
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip() == "completed:" + scenario, result.stdout + result.stderr


HARNESS = (
    PAIR_HARNESS.split("(async()=>{", 1)[0].replace(
        "resolve:value=>resolve({ok:true,json:async()=>value})",
        "respond:(status,value)=>resolve({ok:status>=200&&status<300,json:async()=>value}),"
        "resolve:value=>resolve({ok:true,json:async()=>value})",
    )
    + r"""
const node=(path,sha)=>({source_path:path,sha256:sha.repeat(64)});
const a=node('a.png','a'), b=node('b.png','b'), c=node('c.png','c');
const target={...pair('attempt'),left_source_path:a.source_path,right_source_path:c.source_path,
  left_sha256:a.sha256,right_sha256:c.sha256,reason:'saved reason'};
const saved={pair_id:'saved',decision:'related',origin:'saved',left:a,right:b};
function witness() {
  return {schema_version:1,review_revision:7,source:'C:/generated/source',
    inventory_manifest_sha256:'d'.repeat(64),similarity_run:'C:/generated/similarity',
    attempted:{kind:'pairs',key:'attempt',record:{left_source_path:a.source_path,
      right_source_path:c.source_path,left_sha256:a.sha256,right_sha256:c.sha256,
      decision:'distinct',reason:'draft reason'}},
    distinct_pair:{pair_id:'attempt',decision:'distinct',origin:'attempted',left:a,right:c},
    path:[{kind:'related',...saved},
      {kind:'related',pair_id:'saved2',decision:'related',origin:'saved',left:b,right:c}],
    editable_pairs:[saved,
      {pair_id:'saved2',decision:'related',origin:'saved',left:b,right:c}]};
}
function content(el) {return [el.textContent,...el.children.map(content)].join('\n');}
function saveResult(value,status=400) {
  take('api/pairs','POST').respond(status,{error:'Relationship contradiction',
    relationship_conflict:value});
}
async function rejected(value=witness()) {
  await open([target]);$('pairReason').value='draft reason';$('pairDecision').value='distinct';
  $('pairForm').oninput();$('saveNextPair').click();saveResult(value);await turn();
}
function unchanged() {
  assert.equal($('pairReason').value,'draft reason');
  assert.equal($('pairDecision').value,'distinct');
  assert.equal(controls.get().workflowDirty,true);
  assert.equal(selected(),'attempt');
}
function savedResponse(revision=7) {
  return {revision,pair:{...pair('saved'),left_source_path:a.source_path,
    right_source_path:b.source_path,left_sha256:a.sha256,right_sha256:b.sha256,
    decision:'related',reason:'existing saved reason'}};
}
function inspection() {return $('pairConflictActions').querySelectorAll('button')[0];}
function requestsOf(path) {return requests.filter(r=>r.path.startsWith(path));}
(async()=>{
  if(scenario==='structured_render') {
    await rejected();unchanged();assert.equal(document.activeElement,$('pairMessage'));
    assert.equal($('pairConflict').hidden,false);
    assert.match(content($('pairConflictDistinct')),/attempted.*distinct|distinct.*attempted/i);
    assert.match(content($('pairConflictPath')),/saved.*related|related.*saved/i);
    assert.match(content($('pairConflictPath')),new RegExp(a.sha256));
    assert.equal($('pairConflictActions').querySelectorAll('button').length,2);
    assert.match(inspection().textContent,/discard.*inspect/i);
    $('pairConflictKeep').click();assert.equal(document.activeElement,$('pairReason'));
    assert.equal(posts().length,0);
  }
  if(scenario==='exact_alias') {
    const x=witness();x.attempted.record.right_sha256=a.sha256;
    x.distinct_pair.right={...c,sha256:a.sha256};
    x.path=[{kind:'exact',origin:'inventory',left:a,right:x.distinct_pair.right}];
    x.editable_pairs=[];
    await open([{...target,right_sha256:a.sha256}]);
    $('pairReason').value='draft reason';$('pairDecision').value='distinct';
    $('pairForm').oninput();$('savePair').click();
    $('pairForm').onsubmit({preventDefault(){}});saveResult(x);await turn();
    assert.equal($('pairConflict').hidden,false);
    assert.match(content($('pairConflictPath')),/identical bytes/i);
    assert.equal($('pairConflictActions').querySelectorAll('button').length,0);
    assert.match($('pairConflictGuidance').textContent,/cannot.*separat|cannot.*chang/i);
    unchanged();
  }
  if(['inspect_saved','inspect_failure_retry','identity_mismatch','changed_revision']
      .includes(scenario)) {
    await rejected();inspection().click();
    assert.equal(inspection().disabled,true);unchanged();
    const q=take('api/compare?');assert.match(q.path,/left=a.png&right=b.png/);
    assert.equal(posts().length,0);
    if(scenario==='inspect_failure_retry') {
      q.respond(503,{error:'Generated read failure'});await turn();unchanged();
      assert.equal($('pairConflict').hidden,false);
      assert.equal(document.activeElement,$('pairMessage'));
      inspection().click();take('api/compare?').resolve(savedResponse());await turn();
    } else if(scenario==='identity_mismatch') {
      const wrong=savedResponse();wrong.pair.left_sha256='f'.repeat(64);
      q.resolve(wrong);await turn();unchanged();
      assert.equal($('pairConflict').hidden,false);
      assert.match($('pairMessage').textContent,/identit/i);
      assert.equal(document.activeElement,$('pairMessage'));
    } else {q.resolve(savedResponse(scenario==='changed_revision'?9:7));await turn();}
    if(scenario!=='identity_mismatch') {
      assert.equal($('pairConflict').hidden,true);
      assert.equal($('pairReason').value,'existing saved reason');
      assert.equal(controls.get().workflowDirty,false);
      assert.equal($('saveNextPair').disabled,true);
      assert.equal(document.activeElement,$('pairInfo'));
      assert.equal(posts().length,0);
      if(scenario==='changed_revision') assert.match($('pairMessage').textContent,/revision 9/);
    }
  }
  if(['invalid_witness','stale_revision','wrong_attempt','wrong_reason',
      'wrong_evaluation_set','extra_editable','broken_chain','attempt_as_saved']
      .includes(scenario)) {
    const x=witness();
    if(scenario==='invalid_witness') x.path[0].left.sha256='bad';
    if(scenario==='stale_revision') x.review_revision=6;
    if(scenario==='wrong_attempt') x.attempted.key='another';
    if(scenario==='wrong_reason') x.attempted.record.reason='a different attempt';
    if(scenario==='wrong_evaluation_set') x.attempted.record.evaluation_set='held_out';
    if(scenario==='extra_editable') x.editable_pairs.push({...saved,pair_id:'not in path'});
    if(scenario==='broken_chain') x.path.reverse();
    if(scenario==='attempt_as_saved') {
      x.distinct_pair.origin='saved';x.editable_pairs.push(x.distinct_pair);
    }
    await rejected(x);unchanged();assert.equal($('pairConflict').hidden,true);
    assert.equal($('pairConflictActions').querySelectorAll('button').length,0);
    assert.equal(document.activeElement,$('pairMessage'));
  }
  if(scenario==='reason_normalization') {
    await open([target]);
    for(const reason of ['\u0085\u001c\u001d\u001e\u001f draft reason\u3000',
      '\ufeffdraft reason\ufeff']) {
      $('pairReason').value=reason;$('pairDecision').value='distinct';$('pairForm').oninput();
      $('pairForm').onsubmit({preventDefault(){}});
      const x=witness();x.attempted.record.reason=reason.includes('\ufeff')?reason:'draft reason';
      saveResult(x);await turn();assert.equal($('pairConflict').hidden,false);
      assert.equal($('pairReason').value,reason);
    }
  }
  if(scenario==='draft_change') {
    await rejected();$('pairReason').value='new draft';$('pairForm').oninput();
    assert.equal($('pairConflict').hidden,true);
    assert.equal($('pairConflictActions').querySelectorAll('button').length,0);
    assert.equal($('pairReason').value,'new draft');
  }
  if(scenario==='successful_retry') {
    await rejected();$('pairForm').onsubmit({preventDefault(){}});
    assert.equal($('pairConflict').hidden,true);
    take('api/pairs','POST').resolve({pair_id:'attempt',revision:8});await turn();
    take('api/pairs?').resolve(page([],{revision:8}));await turn();
    assert.equal($('pairConflict').hidden,true);
    assert.match($('pairMessage').textContent,/saved.*revision 8/);
  }
  if(scenario==='generic_error') {
    await rejected();$('pairForm').onsubmit({preventDefault(){}});
    take('api/pairs','POST').respond(409,{error:'Reviews changed'});await turn();
    assert.equal($('pairConflict').hidden,true);unchanged();
    assert.equal($('pairMessage').textContent,'Reviews changed');
  }
  if(scenario==='busy_actions') {
    await rejected();const button=inspection();button.click();button.onclick();
    $('pairConflictKeep').onclick();
    assert.equal(requestsOf('api/compare?').length,1);
    assert.equal(posts().length,0);unchanged();
    take('api/compare?').resolve(savedResponse());await turn();
  }
  if(scenario==='stale_action') {
    await rejected();const button=inspection();
    $('pairReason').value='different draft';$('pairForm').oninput();button.onclick();
    assert.equal(requestsOf('api/compare?').length,0);
    assert.equal($('pairReason').value,'different draft');
  }
  if(scenario==='literal_paths') {
    const x=witness(),path='<script>not executable</script>.png';
    x.path[0].right={...b,source_path:path};x.path[1].left={...b,source_path:path};
    x.editable_pairs[0]={...saved,right:x.path[0].right};
    x.editable_pairs[1]={...x.editable_pairs[1],left:x.path[1].left};
    await rejected(x);assert.equal($('pairConflict').hidden,false);
    assert.ok(content($('pairConflictPath')).includes(path));
    const walk=el=>[el,...el.children.flatMap(walk)];
    assert.ok(walk($('pairConflictPath')).every(el=>!Object.hasOwn(el,'innerHTML')));
  }
  console.log('completed:'+scenario);
})().catch(error=>{console.error(error);process.exitCode=1;});
"""
)
