"use strict";
const $ = id => document.getElementById(id);
const {timeline, sound} = JSON.parse($("study").textContent);
const {shots, chapters, units, fps} = timeline;
const {cues, envelope} = sound;
const chaptersById = new Map(chapters.map(c => [c.id, c]));
const toTime = s => String(Math.floor(s / 60)).padStart(2,"0") + ":" + String(s % 60).padStart(2,"0");
const toNum = i => String(i).padStart(2,"0");
const linked = {S08:"S32", S09:"S26", S11:"S14", S19:"S24", S21:"S22", S02:"S27", S18:"S29", S06:"S38"};
for (const [a,b] of Object.entries(linked)) linked[b] = a;
const types = {cycles:"三维渲染", previsualization:"预演沿用", repeat:"复用 S09", ink:"程序墨迹"};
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
  const b = button(c.name, () => select(shots.findIndex(s => s.part === c.id)));
  b.append(text("span",c.id), c.name);
  $("parts").append(b);
}
shots.forEach((s,i) => {
  const b = button(s.id + " " + s.name, () => select(i));
  const still = document.createElement("img");
  still.src = "images/" + s.id + ".webp";
  still.alt = "";
  const meta = text("span",s.id);
  meta.append(text("time",toTime(s.start_frame / fps)));
  b.append(still,meta);
  $("strip").append(b);
});
function mark(group, index) {
  [...group.children].forEach((node,i) => {
    if (i === index) node.setAttribute("aria-current","true");
    else node.removeAttribute("aria-current");
  });
  const active = group.children[index];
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
  $("chapter").textContent = s.id + "　/　" + c.name;
  $("title").textContent = s.name;
  $("still").src = "images/" + s.id + ".webp";
  $("still").alt = s.name + "，选自第 " + s.still_frame + " 帧（从零计）";
  $("clock").textContent = toTime(s.start_frame/fps) + " — " + toTime(s.end_frame/fps);
  $("frame").textContent = types[s.source] + "　" + (s.end_frame-s.start_frame) + " 帧";
  $("position").textContent = toNum(i+1) + " / " + shots.length + "　" + types[s.source];
  for (const field of ["visual","sound","cut"]) $(field).textContent = s[field];
  $("origin").replaceChildren(...s.units.map(k => item(k,units[k])));
  const notes = lines(s).map(c => item(c.start.toFixed(3)+"–"+c.end.toFixed(3)+" s",c.role));
  $("cues").replaceChildren(...(notes.length ? notes : [text("li","本镜没有独白。")]));
  $("prev").disabled = i === 0;
  $("next").disabled = i === shots.length-1;
  const pair = shots.find(x => x.id === linked[s.id]);
  $("pair").hidden = !pair;
  $("pair").textContent = pair ? "对照 " + pair.id + "　" + pair.name + " →" : "";
  $("message").textContent = "";
  $("fallback").hidden = true;
  mark($("strip"),i);
  mark($("parts"),chapters.indexOf(c));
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
function byId(id) { return shots.findIndex(s => s.id === id); }
const atHash = () => byId(location.hash.slice(1));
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
$("copy").onclick = async () => {
  const s = shots[current];
  const source = Object.fromEntries(s.units.map(k => [k,units[k]]));
  const content = JSON.stringify({reference:timeline.title,fps, ...s,source_notes:source,voice:lines(s)}, null, 2);
  try {
    await navigator.clipboard.writeText(content);
    $("message").textContent = "已复制 "+s.id+" 的 JSON 镜头卡。";
  } catch {
    $("fallback").hidden = false;
    $("card").value = content;
    $("card").select();
  }
};
const ns = "http://www.w3.org/2000/svg";
function svgNode(kind,attrs) {
  const node = document.createElementNS(ns,kind);
  for (const [k,v] of Object.entries(attrs)) node.setAttribute(k,v);
  return node;
}
const pointers = [];
for (const shot of ["S09","S26"]) {
  const row = document.createElement("div");
  row.className="track";
  const b = button("查看 "+shot, () => {
    select(byId(shot));
    $("top").scrollIntoView();
  });
  b.append(shot+" ↗",text("span",toTime(shots[byId(shot)].start_frame/fps)));
  const svg=svgNode("svg",{viewBox:"0 0 800 80",preserveAspectRatio:"none","aria-hidden":"true"});
  svg.append(svgNode("rect",{x:500,y:0,width:25,height:80,class:"beat"}));
  for (const [i,value] of envelope[shot].entries()) {
    const h=Math.max(1, Math.min(80,80*(value+60)/60));
    svg.append(svgNode("rect",{x:5*i+.5,y:80-h,width:4,height:h}));
  }
  const cursor=svgNode("line",{y1:0,y2:80,class:"cursor"});
  pointers.push(cursor);
  svg.append(cursor);
  function point(e) {
    const rect=svg.getBoundingClientRect();
    $("sample").value=Math.floor(160*(e.clientX-rect.left)/rect.width);
    display();
  }
  svg.addEventListener("pointerdown",e => {svg.setPointerCapture(e.pointerId);point(e)});
  svg.addEventListener("pointermove",e => {if (svg.hasPointerCapture(e.pointerId)) point(e)});
  row.append(b,svg);
  $("graphs").append(row);
}
function display() {
  const i=Number($("sample").value);
  const label=(i*envelope.step).toFixed(2)+" s　"+envelope.S09[i].toFixed(1)+" / "+envelope.S26[i].toFixed(1)+" dBFS";
  $("sample").setAttribute("aria-valuetext",label);
  $("readout").textContent=label;
  for (const p of pointers) for (const attr of ["x1","x2"]) p.setAttribute(attr,5*i+2.5);
}
$("sample").oninput=display;
$("beat").onclick=()=>{$("sample").value=100;display()};
$("delta").textContent="第 5.00–5.25 秒，第二遍比第一遍低 "+Math.abs(sound.measurement.thirdBeatDeltaDb).toFixed(2)+" dB。";
display();
select(atHash()<0 ? byId("S09") : atHash(), false);
