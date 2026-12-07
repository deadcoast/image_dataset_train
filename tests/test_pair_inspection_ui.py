"""Native-resolution pair inspection through the shipped reviewer controllers."""

import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest
from test_pair_keyboard_ui import HARNESS as PAIR_HARNESS

ASSETS = Path(__file__).parents[1] / "src/image_dataset_train"


def test_pair_inspection_controls_are_named_and_independent_of_review_fields():
    class Tags(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ids = {}
            self.fields = []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "fieldset":
                self.fields.append(attrs.get("id"))
            if attrs.get("id"):
                self.ids[attrs["id"]] = (attrs, list(self.fields))

        def handle_endtag(self, tag):
            if tag == "fieldset":
                self.fields.pop()

    page = Tags()
    page.feed((ASSETS / "qa_report.html").read_text(encoding="utf-8"))
    for side in ("left", "right"):
        attrs, fields = page.ids[side + "PairViewport"]
        assert attrs["tabindex"] == "0" and attrs["aria-label"]
        assert "pairInspectionHelp" in attrs["aria-describedby"]
        assert not fields
        for action in ("Fit", "Actual", "ZoomIn", "ZoomOut"):
            attrs, fields = page.ids[side + "Pair" + action]
            assert attrs["type"] == "button" and attrs["aria-label"] and not fields
    assert not page.ids["syncPairViews"][1] and not page.ids["resetPairViews"][1]


@pytest.mark.parametrize(
    "scenario",
    [
        "native_scale",
        "independent_views",
        "pointer_pan",
        "pointer_cancel",
        "viewport_keys",
        "loading_key_guard",
        "keyboard_guards",
        "sync_geometry",
        "sync_fit_pan_noop",
        "sync_late_peer",
        "sync_recovery",
        "fit_both",
        "zoom_limits",
        "zoom_limit_focus",
        "zoom_limit_no_focus_steal",
        "resize",
        "hidden_resize",
        "overview_ratios",
        "extreme_ratio",
        "load_failure_retry",
        "retry_focus",
        "retry_no_focus_steal",
        "retry_failure_focus",
        "retry_error_no_focus_steal",
        "stale_pair_load",
        "stale_retry",
        "alias_identity",
        "empty_queue",
        "preview_only",
        "invalid_native_dimensions",
        "static",
    ],
)
def test_pair_inspection_controller(scenario):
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
    PAIR_HARNESS.split("(async()=>{", 1)[0]
    .replace(
        "const elements = new Map(), listeners = new Map(), requests = [], "
        "images = [], mediaLoads = [];",
        "const elements = new Map(), listeners = new Map(), requests = [], "
        "images = [], mediaLoads = [];"
        "const observers = [];let focusDocument=null;",
    )
    .replace(
        "this.classList = {toggle() {}};",
        "this.classList = {toggle() {}};this.style={};"
        "this.clientWidth=300;this.clientHeight=200;this.naturalWidth=0;this.naturalHeight=0;",
    )
    .replace(
        "  scrollIntoView() {}",
        "  set disabled(value) {this._disabled=!!value;"
        "if(value&&focusDocument?.activeElement===this)"
        "focusDocument.activeElement=focusDocument.body;}"
        "  get disabled() {return this._disabled;}"
        "  setPointerCapture(id) {this.captured=id;}"
        "  hasPointerCapture(id) {return this.captured===id;}"
        "  releasePointerCapture(id) {assert.equal(this.captured,id);this.captured=null;}"
        "  scrollIntoView() {}",
    )
    .replace(
        "const entry = name =>",
        "focusDocument=document;document.body=document.activeElement;const entry = name =>",
    )
    .replace(
        "const context = vm.createContext({document,console,URL,URLSearchParams,Map,Promise,",
        "const context = vm.createContext({document,console,URL,URLSearchParams,Map,Promise,"
        "ResizeObserver:class {constructor(callback){this.callback=callback;this.targets=[];"
        "observers.push(this);}observe(target){this.targets.push(target);}},",
    )
    + r"""
function fullPair(index=0) {
  return {...item(index),left_sha256:'a'.repeat(64),right_sha256:'b'.repeat(64),
    left_full_image:'pair-image/left-'+index+'?resolution=full',
    right_full_image:'pair-image/right-'+index+'?resolution=full'};
}
function pending(side,index=0) {
  return mediaLoads.filter(row=>row.url.includes('/pair-image/'+side+'-'+index+'?')).at(-1).image;
}
function loaded(side,width=1200,height=800,index=0) {
  const image=pending(side,index);image.naturalWidth=width;image.naturalHeight=height;
  image.onload();return image;
}
async function ready(items=[fullPair(0),fullPair(1)]) {
  await open(items);loaded('left');loaded('right',600,1200);
}
function transform(side) {
  const match=$(`${side}PairImage`).style.transform.match(
    /^translate\(([-\d.e]+)px, ([-\d.e]+)px\) scale\(([-\d.e]+)\)$/);
  assert.ok(match,'Missing image transform: '+side);return match.slice(1).map(Number);
}
function near(actual,expected) {
  assert.ok(Math.abs(actual-expected)<0.00001,actual+' != '+expected);
}
function box(side,expected) {transform(side).forEach((value,i)=>near(value,expected[i]));}
function point(side,type,values={}) {
  const event={pointerId:1,button:0,isPrimary:true,clientX:100,clientY:100,
    preventDefault(){this.prevented=true;},...values};
  $(`${side}PairViewport`)['onpointer'+type](event);return event;
}
function viewKey(side,key,values={}) {
  const area=$(`${side}PairViewport`);area.focus();
  const event={type:'keydown',key,target:area,defaultPrevented:false,
    preventDefault(){this.defaultPrevented=true;},stopPropagation(){this.stopped=true;},...values};
  area.onkeydown(event);if(!event.stopped) document.dispatchEvent(event);return event;
}
function sync(on=true) {$('syncPairViews').checked=on;$('syncPairViews').onchange();}
function resize(width,height) {
  for(const side of ['left','right']) {$(`${side}PairViewport`).clientWidth=width;
    $(`${side}PairViewport`).clientHeight=height;}
  observers.forEach(observer=>observer.callback());
}
function unchangedDraft() {
  assert.equal($('pairReason').value,'inspection draft');
  assert.equal($('pairDecision').value,'related');
  assert.equal(controls.get().workflowDirty,true);assert.equal(selected(),'p0');
  assert.equal(posts().length,0);
}
function pairRequests() {return requests.filter(row=>/^api\/(pairs|compare)/.test(row.path));}
(async()=>{
  if(scenario==='native_scale') {
    await ready();box('left',[0,0,.25]);box('right',[100,0,1/6]);
    assert.match($('leftPairZoom').textContent,/Fit.*25%.*1200 × 800/);
    assert.match($('rightPairZoom').textContent,/600 × 1200/);
    assert.equal($('leftPairImage').getAttribute('data-full-resolution'),'true');
    assert.match(pending('left').src,/resolution=full&retry=/);
    $('leftPairActual').click();box('left',[-450,-300,1]);
    assert.equal($('leftPairImage').style.width,'1200px');
    assert.equal($('leftPairImage').style.height,'800px');
    assert.equal($('leftPairActual').getAttribute('aria-pressed'),'true');
    assert.equal(posts().length,0);
  }
  if(scenario==='independent_views') {
    await ready();dirty('inspection draft');$('leftPairActual').click();
    $('leftPairZoomIn').click();box('left',[-750,-500,1.5]);box('right',[100,0,1/6]);
    $('leftPairZoomOut').click();box('left',[-450,-300,1]);unchangedDraft();
    assert.equal(pairRequests().length,0);
  }
  if(scenario==='pointer_pan') {
    await ready();dirty('inspection draft');$('leftPairActual').click();
    point('left','down');assert.equal($('leftPairViewport').captured,1);
    point('left','move',{clientX:70,clientY:130});box('left',[-480,-270,1]);
    point('left','move',{clientX:-9000,clientY:9000});box('left',[-900,0,1]);
    point('left','up');assert.equal($('leftPairViewport').captured,null);
    assert.equal($('leftPairViewport').getAttribute('data-dragging'),undefined);
    assert.equal(document.activeElement,$('leftPairViewport'));unchangedDraft();
  }
  if(scenario==='pointer_cancel') {
    await ready();$('leftPairActual').click();point('left','down');point('left','cancel');
    point('left','move',{clientX:0});box('left',[-450,-300,1]);
    point('left','down');$('leftPairViewport').onlostpointercapture();
    point('left','move',{clientX:0});box('left',[-450,-300,1]);
    point('left','down',{button:2});assert.equal($('leftPairViewport').getAttribute('data-dragging'),undefined);
  }
  if(scenario==='viewport_keys') {
    await ready();dirty('inspection draft');viewKey('left','1');
    assert.equal(viewKey('left','ArrowRight').stopped,true);box('left',[-490,-300,1]);
    viewKey('left','ArrowDown',{shiftKey:true});box('left',[-490,-460,1]);
    viewKey('left','+');near(transform('left')[2],1.5);
    viewKey('left','0');box('left',[0,0,.25]);
    viewKey('left','ArrowLeft');box('left',[0,0,.25]);unchangedDraft();
    assert.equal(pairRequests().length,0);
  }
  if(scenario==='loading_key_guard') {
    await open([fullPair(),fullPair(1)]);
    assert.equal($('leftPairActual').disabled,true);
    assert.equal(viewKey('left','ArrowRight').defaultPrevented,true);
    assert.equal(selected(),'p0');assert.equal(pairRequests().length,0);
    loaded('left');viewKey('left','ArrowLeft');assert.equal(selected(),'p0');
    $('pairInfo').focus();key('j');assert.equal(selected(),'p1');
  }
  if(scenario==='keyboard_guards') {
    await ready();$('leftPairActual').click();
    const guarded=[{ctrlKey:true},{altKey:true},{metaKey:true},{isComposing:true},{keyCode:229}];
    for(const values of guarded) {
      assert.equal(viewKey('left','ArrowRight',values).defaultPrevented,false);
      box('left',[-450,-300,1]);assert.equal(selected(),'p0');
    }
  }
  if(scenario==='sync_geometry') {
    await ready();sync();$('leftPairActual').click();box('right',[-150,-500,1]);
    viewKey('left','ArrowRight');box('left',[-490,-300,1]);box('right',[-170,-500,1]);
    viewKey('left','ArrowDown');box('right',[-170,-560,1]);
    sync(false);viewKey('left','ArrowDown');box('right',[-170,-560,1]);
    assert.equal(posts().length,0);
  }
  if(scenario==='sync_fit_pan_noop') {
    await ready();sync();viewKey('left','ArrowRight');
    box('left',[0,0,.25]);box('right',[100,0,1/6]);
    assert.equal($('leftPairFit').getAttribute('aria-pressed'),'true');
    assert.equal($('rightPairFit').getAttribute('aria-pressed'),'true');
    point('left','down');point('left','move',{clientX:0,clientY:0});point('left','up');
    box('left',[0,0,.25]);box('right',[100,0,1/6]);
  }
  if(scenario==='sync_late_peer') {
    await open([fullPair()]);loaded('left');sync();$('leftPairActual').click();
    viewKey('left','ArrowRight');assert.equal($('rightPairActual').disabled,true);
    loaded('right',600,1200);box('right',[-170,-500,1]);
    assert.equal($('rightPairActual').disabled,false);
  }
  if(scenario==='sync_recovery') {
    await open([fullPair()]);loaded('left');pending('right').onerror();sync();
    $('leftPairActual').click();viewKey('left','ArrowRight');
    $('retryRightPairImage').click();loaded('right',600,1200);box('right',[-170,-500,1]);
  }
  if(scenario==='fit_both') {
    await ready();dirty('inspection draft');
    $('leftPairActual').click();$('rightPairActual').click();
    viewKey('left','ArrowRight');$('resetPairViews').click();
    box('left',[0,0,.25]);box('right',[100,0,1/6]);unchangedDraft();
    sync();$('leftPairActual').click();$('leftPairFit').click();
    box('left',[0,0,.25]);box('right',[100,0,1/6]);
  }
  if(scenario==='zoom_limits') {
    await ready();for(let i=0;i<40;i++) $('leftPairZoomIn').click();
    near(transform('left')[2],8);assert.equal($('leftPairZoomIn').disabled,true);
    for(let i=0;i<40;i++) $('leftPairZoomOut').click();
    near(transform('left')[2],.01);assert.equal($('leftPairZoomOut').disabled,true);
    assert.equal(posts().length,0);
  }
  if(['zoom_limit_focus','zoom_limit_no_focus_steal'].includes(scenario)) {
    await ready();
    if(scenario==='zoom_limit_focus') $('leftPairZoomIn').focus();
    else $('pairReason').focus();
    for(let i=0;i<40;i++) $('leftPairZoomIn').click();
    assert.equal(document.activeElement,
      $(scenario==='zoom_limit_focus'?'leftPairViewport':'pairReason'));
    if(scenario==='zoom_limit_focus') $('leftPairZoomOut').focus();
    for(let i=0;i<40;i++) $('leftPairZoomOut').click();
    assert.equal(document.activeElement,
      $(scenario==='zoom_limit_focus'?'leftPairViewport':'pairReason'));
  }
  if(scenario==='resize') {
    await ready();resize(180,240);box('left',[0,60,.15]);box('right',[30,0,.2]);
    $('leftPairActual').click();resize(300,200);box('left',[-450,-300,1]);
    assert.equal(observers.length,1);assert.equal(observers[0].targets.length,2);
  }
  if(scenario==='hidden_resize') {
    await open([fullPair()]);resize(0,0);loaded('left');loaded('right',600,1200);
    assert.equal($('leftPairActual').disabled,true);
    assert.equal($('leftPairImage').style.transform,undefined);
    resize(300,200);box('left',[0,0,.25]);box('right',[100,0,1/6]);
  }
  if(scenario==='overview_ratios') {
    await open([fullPair()]);loaded('left',1200,100);loaded('right',100,1200);
    near(parseFloat($('leftPairOverview').style.width),54);
    near(parseFloat($('leftPairOverview').style.height),4.5);
    near(parseFloat($('rightPairOverview').style.width),50/12);
    near(parseFloat($('rightPairOverview').style.height),50);
    $('leftPairActual').click();assert.equal($('leftPairVisibleArea').style.width,'25%');
    assert.equal($('leftPairVisibleArea').style.height,'100%');
  }
  if(scenario==='extreme_ratio') {
    await open([fullPair()]);loaded('left',1000000,1);loaded('right',1,1000000);
    near(transform('left')[2],.0003);near(transform('right')[2],.0002);
    assert.match($('leftPairZoom').textContent,/0\.030%/);
    assert.match($('rightPairZoom').textContent,/0\.020%/);
    sync();$('leftPairActual').click();near(transform('right')[2],1);
    $('resetPairViews').click();near(transform('left')[2],.0003);
    assert.equal(posts().length,0);
  }
  if(scenario==='load_failure_retry') {
    await open([fullPair()]);dirty('inspection draft');pending('left').onerror();
    assert.equal($('leftPairImage').hidden,true);assert.equal($('leftPairActual').disabled,true);
    assert.equal($('retryLeftPairImage').hidden,false);unchangedDraft();
    $('retryLeftPairImage').click();loaded('left');$('leftPairActual').click();
    viewKey('left','ArrowRight');box('left',[-490,-300,1]);
    // A repeated media retry retains view position and never rereads or resets form drafts.
    $('retryLeftPairImage').onclick();assert.equal($('leftPairActual').disabled,true);
    loaded('left');box('left',[-490,-300,1]);unchangedDraft();
    assert.equal(mediaLoads.filter(row=>row.url.includes('/pair-image/a?')).length,0);
  }
  if(['retry_focus','retry_no_focus_steal'].includes(scenario)) {
    await open([fullPair()]);pending('left').onerror();$('retryLeftPairImage').focus();
    $('retryLeftPairImage').click();
    if(scenario==='retry_no_focus_steal') $('pairReason').focus();
    loaded('left');assert.equal(document.activeElement,
      $(scenario==='retry_focus'?'leftPairViewport':'pairReason'));
  }
  if(['retry_failure_focus','retry_error_no_focus_steal'].includes(scenario)) {
    await open([fullPair()]);dirty('inspection draft');pending('left').onerror();
    $('retryLeftPairImage').focus();$('retryLeftPairImage').click();
    assert.equal(document.activeElement,$('leftPairViewport'));
    assert.equal($('retryLeftPairImage').disabled,true);
    if(scenario==='retry_error_no_focus_steal') $('pairReason').focus();
    pending('left').onerror();assert.equal($('retryLeftPairImage').disabled,false);
    assert.equal(document.activeElement,
      $(scenario==='retry_failure_focus'?'leftPairViewport':'pairReason'));
    unchangedDraft();
  }
  if(scenario==='stale_pair_load') {
    await open([fullPair(),fullPair(1)]);const oldLeft=pending('left'),oldRight=pending('right');
    $('pairNextItem').click();assert.equal(selected(),'p1');
    loaded('left',500,1000,1);loaded('right',800,400,1);const image=$('leftPairImage');
    oldLeft.naturalWidth=1200;oldLeft.naturalHeight=800;oldLeft.onload();oldRight.onerror();
    assert.equal($('leftPairImage'),image);assert.match(image.src,/left-1/);
    assert.equal($('leftPairActual').disabled,false);assert.equal($('retryRightPairImage').hidden,true);
    box('left',[100,0,.2]);assert.equal(observers.length,1);
  }
  if(scenario==='stale_retry') {
    await open([fullPair()]);const old=pending('left');old.onerror();
    $('retryLeftPairImage').click();loaded('left');const image=$('leftPairImage');
    old.naturalWidth=9;old.naturalHeight=9;old.onload();old.onerror();
    assert.equal($('leftPairImage'),image);assert.equal($('retryLeftPairImage').hidden,true);
    assert.match($('leftPairZoom').textContent,/1200 × 800/);
  }
  if(scenario==='alias_identity') {
    const alias={...fullPair(1),left_sha256:'a'.repeat(64),left_source_path:'alias.png'};
    await ready([fullPair(),alias]);$('leftPairActual').click();point('left','down');
    $('pairNextItem').click();assert.equal($('leftPairViewport').captured,null);
    loaded('left',1200,800,1);loaded('right',600,1200,1);
    assert.equal($('leftPairName').textContent,'alias.png');box('left',[0,0,.25]);
    assert.match($('leftPairImage').src,/left-1/);
  }
  if(scenario==='empty_queue') {
    await open([fullPair()]);const old=pending('left');$('refreshPairs').click();
    take('api/pairs').resolve(page([],{total:0}));await turn();
    old.naturalWidth=1200;old.naturalHeight=800;old.onload();resize(300,200);
    assert.equal($('pairDetail').hidden,true);assert.equal($('leftPairImage').hidden,true);
    assert.equal($('leftPairActual').disabled,true);assert.equal($('syncPairViews').disabled,true);
  }
  if(scenario==='preview_only') {
    await open([pair()]);const image=images.at(-2);image.naturalWidth=640;image.naturalHeight=400;
    image.onload();assert.equal($('leftPairActual').disabled,true);
    assert.match($('leftPairZoom').textContent,/Preview only/);
    assert.equal($('leftPairImage').getAttribute('data-full-resolution'),undefined);
  }
  if(scenario==='invalid_native_dimensions') {
    await open([fullPair()]);loaded('left',0,0);
    assert.equal($('leftPairImage').hidden,true);assert.equal($('leftPairActual').disabled,true);
    assert.equal($('retryLeftPairImage').hidden,false);
    assert.equal($('leftPairUnavailable').hidden,false);assert.match($('leftPairUnavailable').textContent,/decoded/);
  }
  if(scenario==='static') {
    assert.equal(observers.length,0);assert.equal($('pairsTab').hidden,true);
    assert.equal($('leftPairViewport').onkeydown,undefined);
    assert.equal(requests.length,0);
  }
  assert.equal(posts().length,0);console.log('completed:'+scenario);
})().catch(error=>{console.error(error);process.exitCode=1;});
"""
)
