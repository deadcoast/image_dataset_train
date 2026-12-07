// Pair inspection owns only view state. Review identity, drafts and saves stay in the workflow.
function createPairInspection(isCurrent) {
  const sides = ["left", "right"], views = new Map();
  let selected = null, synchronized = false, leader = "left";
  const clamp = (value, low, high) => Math.max(low, Math.min(high, value));
  const retryId = side => "retry" + (side === "left" ? "Left" : "Right") + "PairImage";
  const viewport = side => $(side + "PairViewport");
  const usable = side => {
    const view = views.get(side);
    return selected && isCurrent(selected) && view?.ready && view.full;
  };
  function cancelDrag(side) {
    const view = views.get(side), area = viewport(side);
    if (view?.drag && area.hasPointerCapture?.(view.drag.id)) area.releasePointerCapture(view.drag.id);
    if (view) view.drag = null;
    area.removeAttribute("data-dragging");
  }
  function geometry(side) {
    const view = views.get(side), area = viewport(side);
    const width = area.clientWidth, height = area.clientHeight;
    if (!usable(side) || !(width > 0 && height > 0)) return null;
    const fit = Math.min(1, width / view.width, height / view.height);
    const scale = view.mode === "fit" ? fit : view.scale;
    const imageWidth = view.width * scale, imageHeight = view.height * scale;
    const x = imageWidth <= width ? 0.5 : clamp(view.x, width / (2 * imageWidth), 1 - width / (2 * imageWidth));
    const y = imageHeight <= height ? 0.5 : clamp(view.y, height / (2 * imageHeight), 1 - height / (2 * imageHeight));
    return {width, height, fit, scale, x, y, imageWidth, imageHeight,
      left: width / 2 - x * imageWidth, top: height / 2 - y * imageHeight};
  }
  function render(side) {
    const view = views.get(side), area = viewport(side), box = geometry(side);
    const enabled = !!box;
    ["Fit", "Actual", "ZoomIn", "ZoomOut"].forEach(action => $(side + "Pair" + action).disabled = !enabled);
    area.setAttribute("aria-disabled", String(!enabled));
    $(side + "PairFit").setAttribute("aria-pressed", String(enabled && view.mode === "fit"));
    $(side + "PairActual").setAttribute("aria-pressed", String(enabled && view.mode !== "fit" && view.scale === 1));
    if (!enabled) {
      text(side + "PairZoom", view?.ready && !view.full ? "Preview only · full-resolution inspection unavailable" :
        view?.error ? "Image unavailable" : selected ? "Loading image…" : "");
      return;
    }
    const image = $(side + "PairImage");
    image.style.width = view.width + "px"; image.style.height = view.height + "px";
    image.style.transform = `translate(${box.left}px, ${box.top}px) scale(${box.scale})`;
    image.setAttribute("data-full-resolution", "true");
    const percentage = box.scale < 0.001 ? (box.scale * 100).toPrecision(2) : Math.round(box.scale * 1000) / 10;
    text(side + "PairZoom", (view.mode === "fit" ? "Fit · " : "") + percentage + "% · " + view.width + " × " + view.height);
    const zoomIn = $(side + "PairZoomIn"), zoomOut = $(side + "PairZoomOut");
    const focused = document.activeElement;
    zoomIn.disabled = box.scale >= 8;
    zoomOut.disabled = box.scale <= minimumScale();
    if ((focused === zoomIn && zoomIn.disabled) || (focused === zoomOut && zoomOut.disabled)) area.focus();
    const overview = $(side + "PairOverview"), frame = $(side + "PairVisibleArea");
    overview.hidden = false;
    const visibleWidth = Math.min(1, box.width / box.imageWidth), visibleHeight = Math.min(1, box.height / box.imageHeight);
    // A tiny aspect-correct map keeps the current crop in whole-image context.
    const overviewScale = Math.min(54 / view.width, 50 / view.height);
    overview.style.width = view.width * overviewScale + "px";
    overview.style.height = view.height * overviewScale + "px";
    frame.style.width = visibleWidth * 100 + "%"; frame.style.height = visibleHeight * 100 + "%";
    frame.style.left = (box.x - visibleWidth / 2) * 100 + "%";
    frame.style.top = (box.y - visibleHeight / 2) * 100 + "%";
    overview.setAttribute("aria-label", `${side} image visible area: ${Math.round(visibleWidth * 100)}% width, ${Math.round(visibleHeight * 100)}% height`);
  }
  function refresh() {
    sides.forEach(render);
    const ready = sides.some(usable);
    $("syncPairViews").disabled = !ready;
    $("resetPairViews").disabled = !ready;
  }
  function minimumScale() {
    return Math.min(0.01, ...sides.map(side => geometry(side)?.fit || 1));
  }
  function synchronize(side) {
    if (!synchronized) return;
    const source = views.get(side), other = views.get(side === "left" ? "right" : "left");
    // Retain the requested normalized center when one image is already fully visible.
    Object.assign(other, {mode:source.mode, scale:source.scale, x:source.x, y:source.y});
  }
  function change(side, mode, scale) {
    const box = geometry(side);
    if (!box) return;
    cancelDrag(side); leader = side;
    const view = views.get(side);
    Object.assign(view, {mode, scale:clamp(scale, minimumScale(), 8),
      x:mode === "fit" ? 0.5 : box.x, y:mode === "fit" ? 0.5 : box.y});
    synchronize(side); refresh();
  }
  function pan(side, dx, dy) {
    const box = geometry(side);
    if (!box) return;
    const x = box.imageWidth <= box.width ? box.x : clamp(box.x + dx / box.imageWidth,
      box.width / (2 * box.imageWidth), 1 - box.width / (2 * box.imageWidth));
    const y = box.imageHeight <= box.height ? box.y : clamp(box.y + dy / box.imageHeight,
      box.height / (2 * box.imageHeight), 1 - box.height / (2 * box.imageHeight));
    if (x === box.x && y === box.y) return;
    leader = side;
    const view = views.get(side);
    Object.assign(view, {mode:"manual", scale:box.scale, x, y});
    synchronize(side); refresh();
  }
  function load(side, retry = false) {
    if (!selected || !isCurrent(selected)) return;
    cancelDrag(side);
    const pair = selected, view = views.get(side), full = !!pair[side + "_full_image"];
    const button = $(retryId(side));
    // Disabling a focused native button can blur it to the page body. Hand focus
    // to the stable viewport first; completion must never reclaim later user focus.
    if (retry && document.activeElement === button) viewport(side).focus();
    view.ready = false; view.error = false; view.full = full;
    $(side + "PairOverview").hidden = true;
    $(side + "PairImage").removeAttribute("style");
    $(side + "PairImage").removeAttribute("data-full-resolution");
    refresh();
    loadReviewMedia(side + "PairImage", side + "PairUnavailable", retryId(side),
      pair[side + (full ? "_full_image" : "_image")], () => selected === pair && isCurrent(pair),
      side + (full ? " full-resolution image" : " comparison preview"), retry,
      (state, image) => {
        if (selected !== pair || !isCurrent(pair) || views.get(side) !== view) return;
        if (state === "loaded") {
          view.ready = true;
          if (full) {
            view.width = image.naturalWidth; view.height = image.naturalHeight;
            if (!(view.width > 0 && view.height > 0)) {
              view.ready = false; view.error = true; image.hidden = true;
              text(side + "PairUnavailable", "The full-resolution image could not be decoded. Restore the recorded source, then retry.");
              $(side + "PairUnavailable").hidden = false;
              refresh();
              return false;
            }
          }
        } else if (state === "error") { view.ready = false; view.error = true; }
        refresh();
      });
  }
  function clear() {
    selected = null;
    sides.forEach(side => {
      cancelDrag(side);
      views.set(side, {mode:"fit", scale:1, x:0.5, y:0.5, ready:false, full:false, error:false, drag:null});
      const image = $(side + "PairImage");
      image.hidden = true; image.removeAttribute("src"); image.removeAttribute("style");
      image.removeAttribute("data-full-resolution");
      $(side + "PairOverview").hidden = true;
    });
    refresh();
  }
  sides.forEach(side => {
    const area = viewport(side);
    $(side + "PairFit").onclick = () => change(side, "fit", 1);
    $(side + "PairActual").onclick = () => change(side, "manual", 1);
    $(side + "PairZoomIn").onclick = () => change(side, "manual", (geometry(side)?.scale || 1) * 1.5);
    $(side + "PairZoomOut").onclick = () => change(side, "manual", (geometry(side)?.scale || 1) / 1.5);
    $(retryId(side)).onclick = () => load(side, true);
    area.onkeydown = event => {
      if (event.ctrlKey || event.altKey || event.metaKey || event.isComposing || event.keyCode === 229) return;
      const arrows = {ArrowLeft:[-1,0], ArrowRight:[1,0], ArrowUp:[0,-1], ArrowDown:[0,1]};
      if (!arrows[event.key] && !["+", "=", "-", "0", "1", "Home"].includes(event.key)) return;
      // An unavailable or clamped image must never turn a pan key into pair navigation.
      event.preventDefault(); event.stopPropagation();
      if (arrows[event.key]) {
        const step = event.shiftKey ? 160 : 40;
        pan(side, arrows[event.key][0] * step, arrows[event.key][1] * step);
      } else if (["0", "Home"].includes(event.key)) change(side, "fit", 1);
      else if (event.key === "1") change(side, "manual", 1);
      else change(side, "manual", (geometry(side)?.scale || 1) * (event.key === "-" ? 1 / 1.5 : 1.5));
    };
    area.onpointerdown = event => {
      const box = geometry(side);
      if (!box || event.button !== 0 || event.isPrimary === false) return;
      cancelDrag(side); area.focus();
      const view = views.get(side);
      view.drag = {id:event.pointerId, x:event.clientX, y:event.clientY};
      area.setPointerCapture(event.pointerId); area.setAttribute("data-dragging", "true");
      event.preventDefault();
    };
    area.onpointermove = event => {
      const view = views.get(side), drag = view?.drag;
      if (!drag || drag.id !== event.pointerId || !usable(side)) return;
      pan(side, drag.x - event.clientX, drag.y - event.clientY);
      drag.x = event.clientX; drag.y = event.clientY;
      event.preventDefault();
    };
    area.onpointerup = area.onpointercancel = event => {
      if (views.get(side)?.drag?.id === event.pointerId) cancelDrag(side);
    };
    area.onlostpointercapture = () => {
      const view = views.get(side); if (view) view.drag = null;
      area.removeAttribute("data-dragging");
    };
    area.ondragstart = event => event.preventDefault();
  });
  $("syncPairViews").onchange = () => {
    synchronized = $("syncPairViews").checked;
    if (synchronized) {
      const source = usable(leader) ? leader : sides.find(usable);
      if (source) synchronize(source);
    }
    refresh();
  };
  $("resetPairViews").onclick = () => {
    sides.forEach(side => {
      cancelDrag(side); Object.assign(views.get(side), {mode:"fit", scale:1, x:0.5, y:0.5});
    });
    refresh();
  };
  clear();
  // One observer per page, not one per pair. Hidden/zero-size panes wait for a real size.
  if (typeof ResizeObserver !== "undefined") {
    const observer = new ResizeObserver(() => { if (selected && isCurrent(selected)) refresh(); });
    sides.forEach(side => observer.observe(viewport(side)));
  } else if (typeof window !== "undefined") window.addEventListener("resize", refresh);
  return {
    show(pair) {
      clear(); selected = pair; leader = "left";
      if (pair) sides.forEach(side => load(side));
    },
    clear,
  };
}
