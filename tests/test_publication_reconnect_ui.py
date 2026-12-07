"""Exercise publication recovery through the complete shipped reviewer controllers."""

import json
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest
from test_reviewer_recovery_ui import HARNESS as REVIEWER_HARNESS

ASSETS = Path(__file__).parents[1] / "src/image_dataset_train"


def test_publication_reconnect_is_outside_disabled_mutation_fields():
    class Fields(HTMLParser):
        def __init__(self):
            super().__init__()
            self.fields = []
            self.parents = {}

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "fieldset":
                self.fields.append(attrs.get("id"))
            if attrs.get("id"):
                self.parents[attrs["id"]] = list(self.fields)

        def handle_endtag(self, tag):
            if tag == "fieldset":
                self.fields.pop()

    page = Fields()
    page.feed((ASSETS / "qa_report.html").read_text(encoding="utf-8"))
    assert not page.parents["refreshPublication"]
    for control in ("publishGroups", "publishExport", "publicationSeed"):
        assert "publicationFields" in page.parents[control]


@pytest.mark.parametrize(
    "scenario",
    [
        "initial_failure",
        "load_success_order",
        "load_error_order",
        "poll_success_order",
        "poll_error_order",
        "stale_timer",
        "poll_failure",
        "settings_restoration",
        "dirty_before_load",
        "dirty_during_load",
        "start_refresh_success",
        "start_refresh_error",
        "start_error",
        "start_running",
        "start_completed",
    ],
)
def test_publication_controller_reconnect_and_ordering(scenario):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is needed to execute the publication controller")
    result = subprocess.run(
        [node, "-", str(ASSETS), scenario],
        input=HARNESS,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout) == {"scenario": scenario, "status": "passed"}


# Reuse the complete-controller DOM setup, replacing only its inert timer adapter.
# No application source is extracted, rewritten or replaced by a test controller.
HARNESS = (
    REVIEWER_HARNESS.split("const controls =", 1)[0]
    .replace(
        "setTimeout:()=>1,clearTimeout(){},",
        "setTimeout:fn=>{const id=++timerID;timers.set(id,fn);return id;},"
        "clearTimeout:id=>timers.delete(id),",
    )
    .replace(
        "const context = vm.createContext(",
        "let timerID=0; const timers=new Map();\nconst context = vm.createContext(",
    )
)
HARNESS += r"""
const turn=()=>new Promise(resolve=>setImmediate(resolve));
function take(path, method='GET') {
  const index=requests.findIndex(r=>r.path===path&&(r.options.method||'GET')===method);
  assert.notEqual(index,-1,'Missing '+method+' '+path); return requests.splice(index,1)[0];
}
function countStarts() {
  return requests.filter(r=>r.options.method==='POST'&&r.path==='api/publication').length;
}
function state(revision=1) {return {revision,groups:2,pair_counts:{unreviewed:0},
  image_counts:{unreviewed:0},similarity_errors:0};}
function settings(seed=5) {return {captions_run:'saved-captions',export:{validation_ratio:0.2,
  seed,split_strategy:'semantic',resolution:768,repeats:2}};}
function job(kind='idle', revision=1, saved=settings()) {
  const outputs=kind==='idle'?{}:{qa:{path:'qa-'+revision,url:'review-'+revision,
    summary:{images:2,pilot_images:2}}};
  return {status:kind,message:kind+' job '+revision,attempt_id:'attempt-'+revision,
    job_path:'job.json',outputs,settings:saved};
}
function load() {
  const pending=$('refreshPublication').onclick();
  const pair=take('api/pairs?decision=all'), publication=take('api/publication');
  return {pending,pair,publication};
}
async function resolveLoad(request, revision=1, kind='idle', saved=settings()) {
  request.pair.resolve(state(revision));request.publication.resolve(job(kind,revision,saved));
  await request.pending;await turn();
}
async function ready(kind='idle', revision=1) {await resolveLoad(load(),revision,kind);}
function timer() {
  assert.equal(timers.size,1);const [id,fn]=[...timers][0];timers.delete(id);return fn;
}
function submit() {
  return $('publicationForm').onsubmit({preventDefault(){},submitter:{value:'groups'}});
}
function assertCurrent(revision,kind='completed') {
  assert.match($('publicationReadiness').textContent,new RegExp('Current revision '+revision+' '));
  assert.equal($('publicationStatus').textContent,kind+' job '+revision);
  assert.equal($('openPublication').href,'review-'+revision);
  assert.equal($('openPublication').hidden,false);
}
function dirty(seed='73') {
  $('publicationSeed').value=seed;
  $('publicationForm').oninput?.({target:$('publicationSeed')});
}
(async()=>{
  if(scenario==='initial_failure') {
    const old=load();old.pair.reject(new Error('server unavailable'));
    old.publication.resolve(job());
    await old.pending;assert.equal($('publicationFields').disabled,true);
    assert.match($('publicationStatus').textContent+' '+$('publicationReadiness').textContent,
      /server unavailable/);
    assert.equal($('refreshPublication').disabled,false);
    await ready('completed',2);assertCurrent(2);assert.equal($('publicationFields').disabled,false);
  } else if(scenario.startsWith('load_')) {
    const old=load(), newer=load();await resolveLoad(newer,9,'completed');
    if(scenario==='load_success_order') {
      old.pair.resolve(state(3));old.publication.resolve(job('running',3));
    } else {
      old.pair.reject(new Error('old offline failure'));old.publication.resolve(job('running',3));
    }
    await old.pending;assertCurrent(9);assert.equal(timers.size,0);
    assert.equal($('publicationFields').disabled,false);
    assert.equal($('publicationSeed').value,5);
  } else if(scenario.startsWith('poll_')&&scenario!=='poll_failure') {
    await ready('running');timer()();const old=take('api/publication');
    await ready('completed',9);
    if(scenario==='poll_success_order') old.resolve(job('running',3));
    else old.reject(new Error('late poll failure'));
    await turn();assertCurrent(9);assert.equal(timers.size,0);
  } else if(scenario==='stale_timer') {
    await ready('running');const stale=timer();await ready('completed',9);
    const before=requests.length;stale();await turn();assert.equal(requests.length,before);
    assertCurrent(9);assert.equal(timers.size,0);
  } else if(scenario==='poll_failure') {
    await ready('running');timer()();take('api/publication').reject(new Error('server stopped'));
    await turn();assert.match($('publicationStatus').textContent,/server stopped/);
    assert.equal($('publicationFields').disabled,true);
    assert.equal($('refreshPublication').disabled,false);
    assert.equal($('openPublication').href,'review-1');
    assert.equal($('openPublication').hidden,false);
    await ready('completed',9);assertCurrent(9);assert.equal(timers.size,0);
  } else if(scenario==='settings_restoration') {
    await ready('completed');assert.equal($('publicationSeed').value,5);dirty();
    await resolveLoad(load(),2,'completed',settings(90));
    assert.equal($('publicationSeed').value,'73');
    const failure=load();failure.pair.reject(new Error('offline'));
    failure.publication.resolve(job());
    await failure.pending;assert.equal($('publicationSeed').value,'73');
    await resolveLoad(load(),3,'completed',settings(99));
    assert.equal($('publicationSeed').value,'73');
  } else if(scenario==='dirty_before_load'||scenario==='dirty_during_load') {
    if(scenario==='dirty_before_load') dirty();
    const first=load();if(scenario==='dirty_during_load') dirty();
    await resolveLoad(first,1,'completed');assert.equal($('publicationSeed').value,'73');
  } else if(scenario.startsWith('start_refresh_')) {
    await ready();dirty();const start=submit(), post=take('api/publication','POST');
    assert.equal(JSON.parse(post.options.body).expected_revision,1);
    assert.equal(JSON.parse(post.options.body).export.seed,73);
    await resolveLoad(load(),2,'idle');assert.equal($('publicationFields').disabled,true);
    await submit();
    assert.equal(countStarts(),0,'Refreshing an unresolved POST cannot allow a duplicate start');
    if(scenario==='start_refresh_success') post.resolve(job('running',2));
    else post.reject(new Error('ambiguous old POST transport failure'));
    await turn();
    const followup={pair:take('api/pairs?decision=all'),
      publication:take('api/publication'),pending:start};
    await resolveLoad(followup,3,'completed');assertCurrent(3);
    assert.equal($('publicationFields').disabled,false);
    assert.equal($('publicationSeed').value,'73');assert.equal(countStarts(),0);
  } else if(scenario==='start_error') {
    await ready('completed');const start=submit(), post=take('api/publication','POST');
    post.reject(new Error('Reviews changed. Refresh publication status and try again.'));
    await start;assert.equal($('publicationFields').disabled,true);
    assert.equal($('openPublication').href,'review-1');
    assert.match($('publicationStatus').textContent,/Reviews changed/);
    await submit();assert.equal(countStarts(),0);await ready('completed',2);assertCurrent(2);
  } else if(scenario==='start_running') {
    await ready();const start=submit(), post=take('api/publication','POST');
    await submit();assert.equal(countStarts(),0);post.resolve(job('running'));await turn();
    await resolveLoad({pair:take('api/pairs?decision=all'),
      publication:take('api/publication'),pending:start},1,'running');
    assert.equal($('publicationFields').disabled,true);
    timer()();take('api/publication').resolve(job('completed'));
    await turn();assert.equal($('publicationFields').disabled,false);assert.equal(timers.size,0);
    assert.equal($('openPublication').href,'review-1');
  } else if(scenario==='start_completed') {
    await ready();const start=submit(),post=take('api/publication','POST'),raw=job('completed');
    delete raw.outputs.qa.url;post.resolve(raw);await turn();
    assert.notEqual($('openPublication').href,'undefined');
    await resolveLoad({pair:take('api/pairs?decision=all'),
      publication:take('api/publication'),pending:start},1,'completed');
    assertCurrent(1);assert.equal($('publicationFields').disabled,false);
    assert.equal(timers.size,0);
  } else throw new Error('Unknown scenario '+scenario);
  assert.equal(countStarts(),0,'Unsolicited publication mutation');
  console.log(JSON.stringify({scenario,status:'passed'}));
})().catch(error=>{console.error(error);process.exitCode=1;});
"""
