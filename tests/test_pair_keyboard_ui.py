"""Pair keyboard and save-next contracts exercised through the complete live scripts."""

import shutil
import subprocess
from pathlib import Path

import pytest

ASSETS = Path(__file__).parents[1] / "src/image_dataset_train"


@pytest.mark.parametrize(
    "scenario",
    [
        "navigation",
        "shortcut_guards",
        "dirty_busy",
        "invalid",
        "save_success",
        "save_failure",
        "save_reload_failure",
        "filtered_successor",
        "boundary_retained",
        "boundary_removed",
        "last_retained",
        "last_removed",
        "changed_queue",
        "missing_successor",
        "preflight_failure",
        "preflight_stale",
        "manual",
        "recovery",
        "page_navigation",
        "page_navigation_changed",
        "idempotent",
        "malformed_save",
        "invalid_target",
        "evaluation_busy",
    ],
)
def test_pair_keyboard_controller(scenario):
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


HARNESS = r"""

const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm');
const assets = process.argv[2], scenario = process.argv[3];
const elements = new Map(), listeners = new Map(), requests = [], images = [], mediaLoads = [];
class Element {
  constructor(tag = 'div', id = '') {
    this.tagName = tag.toUpperCase(); this.id = id; this.children = []; this.dataset = {};
    this.value = ''; this.textContent = ''; this.disabled = false; this.hidden = false;
    this.checked = false; this.attributes = {}; this.className = ''; this.alt = '';
    this.classList = {toggle() {}};
  }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  setAttribute(name, value) { this.attributes[name] = value; }
  removeAttribute(name) { delete this.attributes[name]; }
  getAttribute(name) { return this.attributes[name]; }
  closest(selector) { return this.isContentEditable ? this : null; }
  replaceWith(replacement) { elements.set(this.id, replacement); }
  focus() { document.activeElement = this; }
  scrollIntoView() {}
  select() {}
  click() { if (!this.disabled) return this.onclick?.({preventDefault(){}}); }
  querySelectorAll(selector) {
    const values = [];
    for (const child of this.children) {
      if (child.tagName === selector.toUpperCase()) values.push(child);
      if (child.querySelectorAll) values.push(...child.querySelectorAll(selector));
    }
    return values;
  }
  set src(value) { this.attributes.src = value; mediaLoads.push({image:this,url:value}); }
  get src() { return this.attributes.src; }
}
const html = fs.readFileSync(assets + '/qa_report.html','utf8');
for (const match of html.matchAll(/<(\w+)[^>]*\bid="([^"]+)"[^>]*>/g)) {
  const element = new Element(match[1],match[2]);
  element.hidden = /\bhidden(?:>|\s)/.test(match[0]);
  element.disabled = /\bdisabled(?:>|\s)/.test(match[0]); elements.set(match[2],element);
}
const $ = id => { assert.ok(elements.has(id),'Unknown element '+id); return elements.get(id); };
const document = {
  activeElement: new Element('body'), getElementById:$,
  createElement: tag => new Element(tag), createTextNode: text => ({textContent:text}),
  addEventListener: (name,fn) => { if(!listeners.has(name)) listeners.set(name,[]);
    listeners.get(name).push(fn); },
  dispatchEvent: event => (listeners.get(event.type)||[]).forEach(fn=>fn(event)),
  querySelectorAll: selector => {
    if(selector==='#workflowTabs button')
      return ['images','content','pairs','publish','training'].map(name=>$(name+'Tab'));
    if(selector==='.queue button, #coverage button')
      return ['queue','pairQueue','coverage'].flatMap(id=>$(id).querySelectorAll('button'));
    const match = selector.match(/^#(\w+) (\w+)$/);
    return match ? $(match[1]).querySelectorAll(match[2]) : [];
  }
};
const entry = name => ({id:name,source_path:name+'.png',sha256:name.repeat(64),labels:[],
  findings:[],subset:null,split:'train',decision:'include',group_id:'group-'+name,pilot:true,
  caption:'caption '+name,caption_origin:'sidecar',caption_characters:9,caption_words:2,
  preview:'previews/'+name+'.jpg',image_uri:'file:///fixture/'+name+'.png',
  width:128,height:192,errors:[],review_commands:{powershell:'fixture'}});
const data = {session:scenario!=='static',entries:scenario==='empty'?[]:[entry('a'),entry('b')],
  summary:{split_state:'preview',review_revision:1,unresolved_pairs:0,images:2,pilot_images:2,
    groups:2,validation_ratio:0},coverage:{strata:[]},
  publication:{export:{validation_ratio:0.1,seed:1,split_strategy:'size',resolution:512,
    repeats:1},runs:'runs',exports:'exports'}};
$('data').textContent = JSON.stringify(data); $('pairFilter').value = 'unreviewed';
const context = vm.createContext({document,console,URL,URLSearchParams,Map,Promise,
  location:{hash:'',href:'http://127.0.0.1:1234/session/'},history:{replaceState(){}},
  navigator:{clipboard:{writeText:async()=>{}}},
  Image:class extends Element { constructor(){super('img');images.push(this);} },
  Event:class {constructor(type){this.type=type;}},
  setTimeout:()=>1,clearTimeout(){},
  fetch:(path,options={})=>new Promise((resolve,reject)=>requests.push({path,options,reject,
    resolve:value=>resolve({ok:true,json:async()=>value})})),
  showPane:name=>['images','content','pairs','publish','training'].forEach(item=>
    $(item+'Pane').hidden=item!==name),loadTraining(){},reportTable(){}});
vm.runInContext(fs.readFileSync(assets+'/qa_preferences.js','utf8'),context);
vm.runInContext(fs.readFileSync(assets+'/qa_report.js','utf8'),context);
vm.runInContext(fs.readFileSync(assets+'/qa_pair_inspection.js','utf8'),context);
vm.runInContext(fs.readFileSync(assets+'/qa_workflow.js','utf8'),context);
const controls = vm.runInContext(`({loadForms,readCorrection,readAssessment,apply,render,
  loadImagePreview,lockNavigation,
  get:()=>({savedReview,imageAssessmentRevision,correctionDirty,assessmentDirty,
    conclusionDirty,workflowDirty,reviewBusy,assessmentBusy}),
  select:index=>{current=index;render();}, empty:()=>{data.entries=[];apply();}})`,context);
const turn = () => new Promise(resolve=>setImmediate(resolve));
function take(path, method) {
  const index = requests.findIndex(item=>item.path.startsWith(path) &&
    (!method||(item.options.method||'GET')===method));
  assert.notEqual(index,-1,'Missing request '+path); return requests.splice(index,1)[0];
}
function review(revision=1,caption='saved caption') {
  return {revision,decision:'include',caption_override:caption,labels:[],subset:null};
}
function assessment(revision=1) {
  return {state:{revision,images:{}},summary:{revision,assessed_images:0,pilot_images:2,
    remaining_images:2,critical_labels:{},conclusion:null}};
}
async function initial() {
  take('api/review/a').resolve(review()); take('api/assessment').resolve(assessment());
  await turn();
}
function dirtyReview() {
  $('editCaption').value='unsaved caption';$('editLabels').value='unsaved labels';
  $('editSubset').value='unsaved subset';$('editReason').value='reason';
  $('correctionForm').oninput({target:$('editCaption')});
}
function dirtyAssessment() {
  $('assessmentNotes').value='unsaved assessment';$('assessmentForm').oninput();
  $('conclusionNotes').value='unsaved conclusion';$('conclusionForm').oninput();
}
function pair(id='p1') {return {pair_id:id,left_source_path:'a.png',right_source_path:'b.png',
  left_image:'pair-image/a',right_image:'pair-image/b',decision:'unreviewed',reason:'saved',
  hamming_distance:2};}
function queue(pairs=[pair()],counts={unreviewed:1},total=pairs.length) {
  return {revision:7,pairs,pair_total:total,pair_next_offset:null,pair_counts:counts,
    image_counts:{include:2},groups:2};
}

function item(index, decision='unreviewed') {
  return {...pair('p'+index),left_source_path:'left-'+index+'.png',
    right_source_path:'right-'+index+'.png',decision};
}
function page(items, {revision=7, offset=0, total=items.length, next=null}={}) {
  return {...queue(items,{unreviewed:total},total),revision,
    pair_offset:offset,pair_next_offset:next};
}
function key(key, options={}) {
  let prevented=false;
  document.dispatchEvent({type:'keydown',key,target:document.activeElement,
    preventDefault(){prevented=true;},...options});
  return prevented;
}
function selected() {
  return $('pairQueue').children.find(
    button=>button.getAttribute('aria-current')==='true')?.dataset.pair;
}
function dirty(reason='specific evidence') {
  $('pairReason').value=reason; $('pairDecision').value='related';$('pairForm').oninput();
}
async function open(items=[item(0),item(1),item(2)], options={}) {
  await initial();
  $('pairsTab').click();
  take('api/pairs').resolve(page(items,options));
  await turn();
}
function posts() { return requests.filter(r=>r.path==='api/pairs'&&r.options.method==='POST'); }
async function resolveSave(reload, result={pair_id:'p0',revision:8}) {
  take('api/pairs','POST').resolve(result);await turn();
  const request=take('api/pairs?'); request.resolve(reload);await turn();
}
(async()=>{
  if(scenario==='navigation') {
    await open(); $('pairInfo').focus();
    assert.equal($('pairPreviousItem').disabled,true);
    assert.equal(key('j'),true);assert.equal(selected(),'p1');
    assert.equal(document.activeElement,$('pairInfo'));
    key('ArrowRight');assert.equal(selected(),'p2');assert.equal($('pairNextItem').disabled,true);
    key('k');
    assert.equal(selected(),'p1');
    $('pairPreviousItem').click();
    assert.equal(selected(),'p0');
    assert.match($('pairInfo').textContent,/left-0/);
  }
  if(scenario==='shortcut_guards') {
    await open();
    for(const tag of ['INPUT','SELECT','TEXTAREA']) {
      document.activeElement=new Element(tag);key('j');key('n');assert.equal(selected(),'p0');
    }
    document.activeElement=new Element('span');document.activeElement.isContentEditable=true;
    key('j');assert.equal(selected(),'p0');
    document.activeElement=new Element('body');
    for(const flag of ['ctrlKey','altKey','metaKey','shiftKey','repeat','isComposing']) {
      assert.equal(key('j',{[flag]:true}),false);assert.equal(selected(),'p0');
    }
    key('j',{keyCode:229});assert.equal(selected(),'p0');
    key('j',{defaultPrevented:true});assert.equal(selected(),'p0');
    assert.equal(posts().length,0);
    $('imagesTab').click();key('j');assert.equal(selected(),'p0');
  }
  if(scenario==='dirty_busy') {
    await open();dirty();$('pairInfo').focus();key('j');
    assert.equal(selected(),'p0');assert.equal($('pairNextItem').disabled,true);
    $('pairNextItem').onclick();$('pairQueue').children[2].onclick();
    assert.equal(selected(),'p0');assert.equal($('pairReason').value,'specific evidence');
    key('n');const save=take('api/pairs','POST');
    key('n');$('saveNextPair').onclick();$('pairForm').onsubmit({preventDefault(){}});
    assert.equal(posts().length,0);assert.equal($('reloadPair').disabled,true);
    key('j');assert.equal(selected(),'p0');
    save.reject(new Error('conflict revision 9'));await turn();
    assert.equal($('pairReason').value,'specific evidence');
    assert.equal(controls.get().workflowDirty,true);
    assert.equal(document.activeElement,$('pairMessage'));
  }
  if(scenario==='invalid') {
    await open();$('pairReason').value='  ';$('pairForm').oninput();$('pairInfo').focus();
    key('s');key('n');await $('pairForm').onsubmit({preventDefault(){}});
    assert.equal(posts().length,0);assert.equal($('savePair').disabled,true);
    dirty();
    $('pairDecision').value='invalid';
    $('pairForm').oninput();
    key('s');
    assert.equal(posts().length,0);
  }
  if(scenario==='save_success') {
    await open();dirty();$('pairInfo').focus();key('s');
    const request=take('api/pairs','POST');
    assert.equal(JSON.parse(request.options.body).expected_revision,7);
    request.resolve({pair_id:'p0',revision:8});await turn();
    take('api/pairs?').resolve(page([item(1),item(2)],{revision:8}));await turn();
    assert.equal(selected(),undefined);assert.equal($('pairDetail').hidden,true);
    assert.match($('pairMessage').textContent,/saved.*revision 8/i);
    assert.equal(document.activeElement,$('pairMessage'));
    assert.equal(controls.get().workflowDirty,false);
  }
  if(scenario==='save_failure') {
    await open();dirty('must survive conflict');$('pairInfo').focus();key('n');
    take('api/pairs','POST').reject(new Error('Review revision conflict'));await turn();
    assert.equal(selected(),'p0');assert.equal($('pairReason').value,'must survive conflict');
    assert.equal(controls.get().workflowDirty,true);
    assert.match($('pairMessage').textContent,/conflict/);
    assert.doesNotMatch($('pairMessage').textContent,/decision saved/);
    assert.equal(document.activeElement,$('pairMessage'));
    key('s');assert.equal(JSON.parse(take('api/pairs','POST').options.body).expected_revision,7);
  }
  if(scenario==='save_reload_failure') {
    await open();
    dirty();
    $('saveNextPair').click();
    take('api/pairs','POST').resolve({pair_id:'p0',revision:8});
    await turn();
    take('api/pairs?').reject(new Error('offline'));await turn();
    assert.equal($('pairDetail').hidden,true);assert.equal($('saveNextPair').disabled,true);
    assert.match($('pairMessage').textContent,/saved.*revision 8.*could not reload/i);
    assert.equal(document.activeElement,$('pairMessage'));
    $('refreshPairs').click();
    take('api/pairs?').resolve(page([item(1),item(2)],{revision:8}));
    await turn();
    assert.equal(selected(),'p1');assert.equal(document.activeElement,$('pairInfo'));
  }
  if(scenario==='filtered_successor') {
    await open();$('pairQueue').children[1].click();dirty();$('saveNextPair').click();
    await resolveSave(page([item(0),item(2)],{revision:8}),{pair_id:'p1',revision:8});
    assert.equal(selected(),'p2');assert.equal(document.activeElement,$('pairInfo'));
    assert.match($('pairMessage').textContent,/saved.*next pair/i);
  }
  if(['boundary_retained','boundary_removed','preflight_failure','preflight_stale']
      .includes(scenario)) {
    const items=Array.from({length:20},(_,i)=>item(i));await open(items,{total:22,next:20});
    if(scenario==='boundary_retained') $('pairFilter').value='all';
    $('pairQueue').children[19].click();dirty();$('saveNextPair').click();
    const next=take('api/pairs?');
    assert.match(next.path,/offset=20/);
    assert.equal(posts().length,0);
    key('n');assert.equal(posts().length,0);
    if(scenario==='preflight_failure'||scenario==='preflight_stale') {
      if(scenario==='preflight_failure') next.reject(new Error('offline'));
      else next.resolve(page([item(20),item(21)],{revision:9,offset:20,total:22}));
      await turn();assert.equal(posts().length,0);assert.equal(selected(),'p19');
      assert.equal($('pairReason').value,'specific evidence');
      assert.equal(controls.get().workflowDirty,true);
      assert.equal(document.activeElement,$('pairMessage'));
      assert.doesNotMatch($('pairMessage').textContent,/decision saved/i);
    } else {
      next.resolve(page([item(20),item(21)],{offset:20,total:22}));await turn();
      take('api/pairs','POST').resolve({pair_id:'p19',revision:8});await turn();
      const reload=take('api/pairs?');
      if(scenario==='boundary_retained') {
        assert.match(reload.path,/offset=20/);
        reload.resolve(page([item(20),item(21)],{revision:8,offset:20,total:22}));
      } else {
        assert.match(reload.path,/offset=0/);
        reload.resolve(page([...items.slice(0,19),item(20)],{revision:8,total:21,next:20}));
      }
      await turn();
      assert.equal(selected(),'p20');
      assert.equal(document.activeElement,$('pairInfo'));
    }
  }
  if(scenario==='last_retained'||scenario==='last_removed') {
    await open([item(0)]);if(scenario==='last_retained')$('pairFilter').value='all';
    dirty();$('saveNextPair').click();
    await resolveSave(page(scenario==='last_retained'?[item(0,'related')]:[],{revision:8}));
    assert.equal(selected(),scenario==='last_retained'?'p0':undefined);
    assert.match($('pairMessage').textContent,/last pair/i);
    assert.equal(document.activeElement,$('pairMessage'));
  }
  if(scenario==='changed_queue'||scenario==='missing_successor') {
    await open();dirty();$('saveNextPair').click();
    await resolveSave(page(scenario==='changed_queue'?[item(1),item(2)]:[item(2)],
      {revision:scenario==='changed_queue'?9:8}));
    assert.equal(selected(),undefined);assert.equal($('pairDetail').hidden,true);
    assert.match($('pairMessage').textContent,/saved.*choose a pair/i);
    assert.equal(document.activeElement,$('pairMessage'));
  }
  if(scenario==='manual') {
    await open();
    $('manualLeft').value='left';
    $('manualRight').value='right';
    $('comparePair').click();
    take('api/compare').resolve({pair:item(99),revision:7});await turn();
    assert.equal($('saveNextPair').disabled,true);assert.equal($('pairNextItem').disabled,true);
    dirty();$('pairInfo').focus();key('n');assert.equal(posts().length,0);
    key('s');take('api/pairs','POST').resolve({pair_id:'p99',revision:8});await turn();
    take('api/compare').resolve({pair:item(99,'related'),revision:8});await turn();
    assert.equal($('leftPairName').textContent,'left-99.png');
    assert.equal(document.activeElement,$('pairMessage'));
  }
  if(scenario==='recovery') {
    await open();
    dirty();
    $('reloadPair').click();
    take('api/compare').reject(new Error('offline'));
    await turn();
    assert.equal(document.activeElement,$('pairMessage'));
    assert.equal($('pairReason').value,'specific evidence');
    $('reloadPair').click();take('api/compare').resolve({pair:item(0),revision:8});await turn();
    assert.equal(document.activeElement,$('pairInfo'));assert.equal($('pairReason').value,'saved');
  }

  if(scenario==='page_navigation') {
    const items=Array.from({length:20},(_,i)=>item(i));await open(items,{total:21,next:20});
    $('pairQueue').children[19].click();$('pairInfo').focus();key('j');
    const forward=take('api/pairs?');assert.match(forward.path,/offset=20/);
    key('j');assert.equal(requests.filter(r=>r.path.startsWith('api/pairs?')).length,0);
    forward.resolve(page([item(20)],{offset:20,total:21}));
    await turn();
    assert.equal(selected(),'p20');
    key('k');const previous=take('api/pairs?');assert.match(previous.path,/offset=0/);
    previous.resolve(page(items,{total:21,next:20}));await turn();assert.equal(selected(),'p19');
    assert.equal(document.activeElement,$('pairInfo'));
  }
  if(scenario==='page_navigation_changed') {
    const items=Array.from({length:20},(_,i)=>item(i));await open(items,{total:22,next:20});
    $('pairQueue').children[19].click();$('pairInfo').focus();key('j');
    take('api/pairs?').resolve(page([item(21)],{revision:8,offset:20,total:21}));await turn();
    assert.equal(selected(),undefined);assert.equal($('pairDetail').hidden,true);
    assert.match($('pairMessage').textContent,/queue changed.*choose a pair/);
    assert.equal(document.activeElement,$('pairMessage'));
  }
  if(scenario==='idempotent') {
    await open([item(0,'related'),item(1,'related')]);$('pairFilter').value='all';
    $('saveNextPair').click();
    await resolveSave(page([item(0,'related'),item(1,'related')]),{pair_id:'p0',revision:7});
    assert.equal(selected(),'p1');
    assert.match($('pairMessage').textContent,/saved.*revision 7.*next pair/i);
  }
  if(scenario==='malformed_save') {
    await open();dirty();$('saveNextPair').click();
    take('api/pairs','POST').resolve({pair_id:'wrong-pair',revision:8});await turn();
    assert.equal(selected(),'p0');assert.equal(controls.get().workflowDirty,true);
    assert.equal($('pairReason').value,'specific evidence');
    assert.doesNotMatch($('pairMessage').textContent,/decision saved/);
    assert.equal(requests.filter(r=>r.path.startsWith('api/pairs?')).length,0);
    $('pairForm').onsubmit({preventDefault(){}});
    assert.equal(JSON.parse(take('api/pairs','POST').options.body).expected_revision,7);
  }
  if(scenario==='invalid_target') {
    await open([{...item(0),right_source_path:'left-0.png'}]);
    assert.equal($('savePair').disabled,true);assert.equal($('saveNextPair').disabled,true);
    $('pairForm').onsubmit({preventDefault(){}});$('saveNextPair').onclick();
    assert.equal(posts().length,0);
  }
  if(scenario==='evaluation_busy') {
    await open();$('evaluatePairs').click();take('api/similarity-evaluation','POST');
    assert.equal($('savePair').disabled,true);assert.equal($('saveNextPair').disabled,true);
    $('pairInfo').focus();key('s');key('n');key('j');
    $('pairForm').onsubmit({preventDefault(){}});
    assert.equal(posts().length,0);
    assert.equal(selected(),'p0');
  }
  console.log('completed:'+scenario);
})().catch(error=>{console.error(error);process.exitCode=1;});
"""
