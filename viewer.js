"use strict";
const $ = id => document.getElementById(id);
const timeline = JSON.parse($("study").textContent);
const {shots, chapters, units, fps} = timeline;
const {cover, cues, pairs: linked, comparison} = timeline;
const chaptersById = new Map(chapters.map(c => [c.id, c]));
function toTime(seconds) {
  const ms = Math.round(seconds*1000);
  return toNum(Math.floor(ms/60000))+":"+toNum(Math.floor(ms/1000)%60)
    + (ms%1000 ? "."+String(ms%1000).padStart(3,"0") : "");
}
const toNum = i => String(i).padStart(2,"0");
const types = {cycles:"三维渲染", previsualization:"预演沿用", repeat:"画面复用", ink:"程序墨迹"};
let current = -1;
function button(label, onClick) {
  const b = document.createElement("button");
  b.type = "button";
  b.setAttribute("aria-label", label);
  b.addEventListener("click", onClick);
  return b;
}
function text(tag, value) {
  const t = document.createElement(tag);
  t.textContent = value;
  return t;
}
for (const c of chapters) {
  $("chapters").add(new Option(c.id+"　"+c.name,c.id));
  const b = button(c.name, () => select(shots.findIndex(s => s.part === c.id)));
  b.append(text("span",c.id), c.name);
  $("parts").append(b);
}
$("chapters").onchange = () => select(shots.findIndex(s => s.part === $("chapters").value));
const tiles = [];
function fallbackTile(i) {
  const still = document.createElement("img");
  still.loading = "lazy";
  still.alt = "";
  still.src = "images/" + shots[i].id + ".webp";
  return still;
}
shots.forEach((s,i) => {
  const b = button(s.id + " " + s.name, () => select(i));
  b.tabIndex = -1;
  const still = timeline.strip_columns ? document.createElement("canvas") : fallbackTile(i);
  if (timeline.strip_columns) {
    still.setAttribute("aria-hidden","true");
    tiles.push(still);
  }
  const meta = text("span",s.id);
  meta.append(text("time",toTime(s.start_frame / fps)));
  b.append(still,meta);
  $("strip").append(b);
});
// One contact sheet for the strip, one full-size file for the selected shot.
if (tiles.length) {
  const image = new Image();
  const columns = timeline.strip_columns;
  const fail = () => tiles.forEach((tile,i) => tile.replaceWith(fallbackTile(i)));
  image.onerror = fail;
  image.onload = () => {
    const w = image.naturalWidth / columns;
    const h = image.naturalHeight / Math.ceil(tiles.length / columns);
    if (!Number.isInteger(w) || !Number.isInteger(h)) return fail();
    for (const [i,tile] of tiles.entries()) {
      const ctx = tile.getContext("2d");
      if (!ctx) return fail();
      tile.width = w;
      tile.height = h;
      ctx.drawImage(image, (i%columns)*w, Math.floor(i/columns)*h, w,h, 0,0,w,h);
    }
  };
  image.src = "images/strip.webp";
}
function mark(group, index) {
  const previous = group.querySelector("[aria-current]");
  const active = group.children[index];
  if (previous !== active) {
    if (previous) {
      previous.removeAttribute("aria-current");
      if (group.id === "strip") previous.tabIndex = -1;
    }
    active.setAttribute("aria-current","true");
    if (group.id === "strip") active.tabIndex = 0;
  }
  const offset = active.getBoundingClientRect().left - group.getBoundingClientRect().left;
  group.scrollLeft += offset - (group.clientWidth - active.offsetWidth) / 2;
}
function item(key, value) {
  const li = document.createElement("li");
  li.append(text("span",key),value);
  return li;
}
function lines(s) {
  return cues.filter(c => c.start*fps < s.end_frame && c.end*fps > s.start_frame);
}
function select(i, update=true) {
  if (!shots[i]) return;
  current = i;
  const s = shots[i];
  const c = chaptersById.get(s.part);
  $("chapters").value = c.id;
  $("chapter").textContent = s.id + "　/　" + c.name;
  $("title").textContent = s.name;
  if (s.source === "剪辑示意图") $("title").append(text("span","示意图"));
  $("still").src = "images/" + s.id + ".webp";
  $("still").alt = s.name + (s.still_frame == null ? "" : "，选自第 " + s.still_frame + " 帧（从零计）");
  const source = Object.hasOwn(types,s.source) ? types[s.source] : (s.source || "");
  $("clock").textContent = toTime(s.start_frame/fps) + " — " + toTime(s.end_frame/fps);
  $("frame").textContent = source + "　" + (s.end_frame-s.start_frame) + " 帧";
  $("position").textContent = toNum(i+1) + " / " + shots.length + "　" + source;
  for (const field of ["visual","sound","cut"]) $(field).textContent = s[field];
  $("origin").replaceChildren(...s.units.map(k => item(k,units[k])));
  $("origin").parentElement.hidden = s.units.length === 0;
  $("cues").parentElement.hidden = cues.length === 0;
  document.querySelector("details").hidden = !s.units.length && !cues.length;
  const notes = lines(s).map(c => item(c.start.toFixed(3)+"–"+c.end.toFixed(3)+" s",c.role));
  $("cues").replaceChildren(...(notes.length ? notes : [text("li","本镜没有登记人声。")]));
  $("prev").disabled = i === 0;
  $("next").disabled = i === shots.length-1;
  if ($("lightbox").open) bigPicture();
  const pair = shots.find(x => x.id === linked[s.id]);
  $("pair").hidden = !pair;
  $("pair").textContent = pair ? "对照 " + pair.id + "　" + pair.name + " →" : "";
  $("message").textContent = "";
  $("fallback").hidden = true;
  mark($("strip"),i);
  mark($("parts"),chapters.indexOf(c));
  if (!$("matches").hidden) updateCount();
  if (timeline.dialogues) document.dispatchEvent(new CustomEvent("shotchange", {detail:s.id}));
  if (update) {
    // File origins can disallow history.replaceState. Navigation still works.
    try { history.replaceState(null,"","#"+s.id); } catch {}
  }
}
window.addEventListener("resize", () => {
  if (current < 0) return;
  mark($("strip"),current);
  mark($("parts"),chapters.indexOf(chaptersById.get(shots[current].part)));
});
function bigPicture() {
  $("large").src = $("still").src;
  $("large").alt = $("still").alt;
  $("caption").textContent = shots[current].id+"　"+shots[current].name;
  $("earlier").disabled = $("prev").disabled;
  $("later").disabled = $("next").disabled;
}
$("enlarge").onclick = () => {bigPicture(); $("lightbox").showModal()};
$("dismiss").onclick = () => $("lightbox").close();
$("earlier").onclick = () => select(current-1);
$("later").onclick = () => select(current+1);
$("lightbox").onclick = e => {if(e.target === $("lightbox")) $("lightbox").close()};

const searchText = shots.map(s => [
  s.name, s.visual, s.sound, s.cut, ...s.units, ...s.units.map(k => units[k]),
  ...lines(s).map(c => c.role)
].join(" ").toLowerCase());
let hits = [];
function updateCount() {
  const n = hits.indexOf(current);
  $("results").textContent = hits.length ? (n === -1 ? "共 "+hits.length+" 镜" :
      "匹配 "+(n+1)+" / "+hits.length) : "没有匹配的镜头";
  $("last-hit").hidden = $("next-hit").hidden = hits.length < 2;
}
function jump(step) {
  if (!hits.length) return;
  const n = hits.indexOf(current);
  select(hits[n < 0 ? 0 : (n+step+hits.length)%hits.length]);
}
function clearSearch() {
  hits = [];
  $("matches").hidden = true;
}
function findShot() {
  const q = $("query").value.trim().normalize("NFKC").toLowerCase();
  if (!q) { clearSearch(); return; }
  const number = /^s?([0-9]{1,6})$/.exec(q);
  const time = /^([0-9]+):([0-5]?[0-9](?:\.[0-9]{1,3})?)$/.exec(q);
  hits = [];
  shots.forEach((s,i) => {
    const ms = time ? Math.round((Number(time[1])*60+Number(time[2]))*1000) : 0;
    if (number ? Number(s.id.slice(1)) === Number(number[1]) :
        time ? Math.round(s.start_frame*1000/fps) <= ms && ms < Math.round(s.end_frame*1000/fps) :
        searchText[i].normalize("NFKC").includes(q)) hits.push(i);
  });
  $("matches").hidden = false;
  updateCount();
  if (hits.length) select(hits[0]);
}
$("query").oninput = clearSearch;
$("query").onkeydown = e => {
  if (e.isComposing) return;
  if (e.key === "Enter") { e.preventDefault(); hits.length ? jump(1) : findShot(); }
  if (e.key === "Escape") clearSearch();
};
$("go").onclick = () => hits.length ? jump(1) : findShot();
$("last-hit").onclick = () => jump(-1);
$("next-hit").onclick = () => jump(1);
$("clear").onclick = () => { $("query").value = ""; clearSearch(); $("query").focus(); };
function byId(id) { return shots.findIndex(s => s.id === id); }
const atHash = () => byId(location.hash.slice(1).toUpperCase());
$("pair").onclick = () => select(byId(linked[shots[current].id]));
$("prev").onclick = () => select(current-1);
$("next").onclick = () => select(current+1);
window.addEventListener("hashchange", () => select(atHash(),false));
window.addEventListener("keydown", e => {
  if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || e.target.matches("input,textarea,select,[contenteditable]")) return;
  if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
    e.preventDefault();
    select(current + (e.key === "ArrowRight" ? 1 : -1));
    if ($("strip").contains(document.activeElement)) $("strip").children[current].focus({preventScroll:true});
  }
});
async function copy(value,label) {
  const key = current;
  $("fallback").hidden = true;
  try {
    await navigator.clipboard.writeText(value);
    if (key === current) $("message").textContent = "已复制 " + shots[key].id + " 的" + label;
  } catch {
    if (key !== current) return;
    $("fallback").hidden = false;
    $("card").value = value;
    $("card").select();
  }
}
$("share").onclick = () => {
  const url = new URL(location.href);
  url.search = "";
  url.hash = shots[current].id;
  copy(url.href, "链接");
};
$("copy").onclick = () => {
  const s = shots[current];
  const source = Object.fromEntries(s.units.map(k => [k,units[k]]));
  const card = {reference:timeline.title,fps, ...s,source_notes:source,voice:lines(s)};
  if (timeline.dialogues) card.dialogues = timeline.dialogues.filter(q => s.units.includes(q.id));
  copy(JSON.stringify(card,null,2), "JSON 镜头卡");
};

function soundPlot({title,note,ids,step,series,index,count,offsets=[]}) {
  $("compare").hidden = false;
  const labels = offsets.length ? ["试听 A", "试听 B"] : ids;
  $("compare-tag").textContent = "声音实验　 /　" + labels.join(" × ");
  if (offsets.length) $("beat").textContent="回到起音";
  $("compare-title").textContent = title;
  $("compare-note").textContent = note;
  const bins = series[0].length;
  const sample = $("sample");
  sample.max = bins-1;
  sample.value = index;
  $("limit").textContent = Number((bins*step).toFixed(3))+" s";
  const pointers = [];
  const floor = Math.min(-60, 10*Math.floor(Math.min(...series.flat())/10));
  function svgNode(kind,attrs) {
    const node = document.createElementNS("http://www.w3.org/2000/svg",kind);
    for (const [k,v] of Object.entries(attrs)) node.setAttribute(k,v);
    return node;
  }
  function display() {
    const i=Number(sample.value);
    const label=Number((i*step).toFixed(3))+" s　"+series.map(s => s[i].toFixed(1)).join(" / ")+" dBFS";
    sample.setAttribute("aria-valuetext",label);
    $("readout").textContent=label;
    for (const p of pointers) for (const attr of ["x1","x2"]) p.setAttribute(attr,5*i+2.5);
  }
  ids.forEach((shot,j) => {
    const row = document.createElement("div");
    row.className="track";
    const b = button("查看 "+shot, () => {
      select(byId(shot));
      $("top").scrollIntoView();
    });
    b.append(labels[j]+" ↗",text("span",toTime(offsets[j] ?? shots[byId(shot)].start_frame/fps)));
    const svg=svgNode("svg",{viewBox:"0 0 "+(bins*5)+" 80",preserveAspectRatio:"none","aria-hidden":"true"});
    svg.append(svgNode("rect",{x:index*5,y:0,width:count*5,height:80,class:"beat"}));
    for (const [i,value] of series[j].entries()) {
      const h=Math.max(1, Math.min(80,80*(value-floor)/(-floor)));
      svg.append(svgNode("rect",{x:5*i+.5,y:80-h,width:4,height:h}));
    }
    const cursor=svgNode("line",{y1:0,y2:80,class:"cursor"});
    pointers.push(cursor);
    svg.append(cursor);
    function point(e) {
      const rect=svg.getBoundingClientRect();
      sample.value=Math.floor(bins*(e.clientX-rect.left)/rect.width);
      display();
    }
    svg.addEventListener("pointerdown",e => {svg.setPointerCapture(e.pointerId);point(e)});
    svg.addEventListener("pointermove",e => {if (svg.hasPointerCapture(e.pointerId)) point(e)});
    row.append(b,svg);
    $("graphs").append(row);
  });
  sample.oninput=display;
  $("beat").onclick=()=>{sample.value=index;display()};
  const powers=series.map(row=>row.slice(index,index+count).reduce((sum,v)=>sum+10**(v/10),0));
  const db=10*Math.log10(powers[1]/powers[0]);
  const change=Math.abs(db)<.005 ? "相同" : (db<0?"低 ":"高 ")+Math.abs(db).toFixed(2)+" dB";
  $("delta").textContent="第 "+(index*step).toFixed(2)+"–"+((index+count)*step).toFixed(2)
    +" 秒，"+labels[1]+" 与 "+labels[0]+" 相比"+change+"。";
  display();
}
if (comparison) soundPlot(comparison);
select(atHash()<0 ? byId(cover) : atHash(), false);
if (comparison && location.hash === "#compare") $("compare").scrollIntoView();
