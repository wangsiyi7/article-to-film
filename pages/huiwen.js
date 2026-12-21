// Supplement for the dialogue film. All state stays inside this page.
(() => {
  "use strict";
  const groups = timeline.dialogues;
  const panels = ["chatgpt","gemini"];
  const control = $("turns");
  function noteLink(label, shot) {
    const link = text("a", label + " · " + shot + " ↗");
    link.href = "#" + shot;
    return link;
  }
  function pointTo(hash) {
    if (location.hash === hash) follow();
    else location.hash = hash;
  }
  function updateLink() {
    const q = groups.find(q => shots[current].units.includes(q.id));
    const related = $("related");
    related.hidden = !q;
    if (q) {
      related.textContent = "对读 "+q.id+" ↓";
      related.onclick = () => pointTo("#"+q.id);
    }
  }
  document.addEventListener("shotchange",updateLink);
  updateLink();
  for (const group of groups) {
    const b = button(group.id + " " + group.title, () => pointTo("#"+group.id));
    b.textContent = group.id;
    b.title = group.title;
    control.append(b);
  }
  let active;
  function present(group) {
    active = group;
    for (const b of control.children) b.setAttribute("aria-pressed", String(b.textContent===group.id));
    $("origin-code").textContent = group.id+"　 /　"+group.relation+"　·　作者提问摘要";
    $("question-title").textContent = group.title;
    $("question").textContent = group.question;
    $("next-question").textContent = group.turn;
    $("q-status").textContent = "";
    $("q-address").hidden = true;
    for (const field of panels) {
      const side = group[field];
      const name = field === "chatgpt" ? "ChatGPT" : "Gemini";
      const node = $(field);
      node.classList.toggle("absent", !side);
      node.replaceChildren(text("h3",name));
      if (!side) {
        node.append(text("span","此侧未见对应轮次"),text("p","保留这个空位，不用另一边的回答补齐。"));
        continue;
      }
      node.append(text("span",side.id+"　 /　 回答摘要"),text("p",side.answer));
      const links = document.createElement("div");
      links.className = "turn-links";
      links.append(noteLink("看提问",side.shot));
      for (const r of side.responses) links.append(noteLink(r.id+" 节述",r.shot));
      node.append(links);
    }
  }
  function follow() {
    const hash = location.hash.slice(1);
    if (hash === "H01") { select(byId("S096"),false); $("top").scrollIntoView(); return; }
    const q = groups.find(q=>q.id===hash || panels.some(f=>q[f]?.id===hash));
    if (q) {
      present(q);
      $("dialogues").scrollIntoView();
    } else if (byId(hash) !== -1) {
      $("top").scrollIntoView();
    } else if (["dialogues","recut","your-turn","compare","lab"].includes(hash)) {
      $(hash).scrollIntoView();
    }
  }
  present(groups[0]);
  window.addEventListener("hashchange",follow);
  $("link-q").onclick = async () => {
    const link = new URL(location.href);
    link.search = "";
    link.hash = active.id;
    try {
      await navigator.clipboard.writeText(link.href);
      $("q-status").textContent = "已复制本组链接";
    } catch {
      $("q-address").value = link.href;
      $("q-address").hidden = false;
      $("q-address").select();
    }
  };

  // One browser arrangement of the nine note events in the film's original
  // 120 BPM miniature. Both buttons replay the very same audio buffer.
  function miniature(ctx) {
    const score = [
      [.030,50,.80,.80,-.14],[.048,66,.99,.89,.18],[.268,57,.72,.54,-.03],
      [.511,69,.58,.92,.19],[.756,64,.32,.49,.05],[1.024,55,.78,.72,-.16],
      [1.049,59,.72,.48,-.02],[1.077,67,.46,.77,.18],[1.503,62,.40,.89,.05]
    ];
    const rate = ctx.sampleRate;
    const out = ctx.createBuffer(2,rate*2,rate);
    let seed = 54819;
    function noise() {
      seed = (Math.imul(seed,1664525)+1013904223) >>> 0;
      return seed / 2147483648 - 1;
    }
    for (const [when,key,hold,gain,pan] of score) {
      const first = Math.round(when*rate);
      const size = Math.round(rate/(440*2**((key-69)/12)));
      const line = Float32Array.from({length:size},noise);
      // Damp a plucked string and pan it a little away from the centre.
      let previous = 0;
      for (let i=0; i < Math.min(out.length-first,(hold+.12)*rate); i++) {
        const j=i%size;
        const value=line[j];
        line[j]=.995*(value+previous)/2;
        previous=value;
        const age=i/rate;
        const envelope=Math.min(1,age/.003)*Math.exp(-age*3.7-Math.max(0,age-hold)*32);
        const y=.19*gain*value*envelope;
        out.getChannelData(0)[first+i]+=y*(1-pan);
        out.getChannelData(1)[first+i]+=y*(1+pan);
      }
    }
    for (let ch=0;ch<2;ch++) {
      const data=out.getChannelData(ch);
      for(let k=1;k<=rate*.04;k++) data[data.length-k]*=k/(rate*.04);
    }
    return out;
  }
  let audio, buffer, playing, ticket=0;
  const plays=[$("play-a"),$("play-b")];
  function stop() {
    ticket++;
    if (playing) {
      playing.onended = null;
      playing.stop();
      playing.disconnect();
      playing = null;
    }
    plays.forEach((b,i)=>{
      b.textContent="▶　试听 "+(i===0?"A":"B");
      b.setAttribute("aria-pressed","false");
    });
    $("playing").textContent="";
  }
  async function listen(index) {
    const toggle = plays[index].getAttribute("aria-pressed")==="true";
    stop();
    if (toggle) return;
    const id=ticket;
    try {
      audio ??= new AudioContext();
      await audio.resume();
      if (id!==ticket) return;
      buffer ??= miniature(audio);
      playing=audio.createBufferSource();
      playing.buffer=buffer;
      playing.connect(audio.destination);
      playing.onended=() => {
        if (id!==ticket) return;
        playing.disconnect();
        playing=null;
        stop();
        $("playing").textContent="已听完 "+(index===0?"A":"B");
      };
      plays[index].setAttribute("aria-pressed","true");
      plays[index].textContent="■　停止 "+(index===0?"A":"B");
      playing.start();
    } catch {
      stop();
      $("playing").textContent="当前浏览器无法试听，请在正片里回听两个标注时段。";
    }
  }
  plays.forEach((b,i)=>{ b.onclick=()=>listen(i); });
  stop();
  window.addEventListener("pagehide",stop);
  $("reveal").onclick = () => {
    const show = $("ranks").hidden;
    for (const id of ["ranks","rank-a","rank-b"]) $(id).hidden=!show;
    $("reveal").setAttribute("aria-expanded",String(show));
    $("reveal").textContent=show?"收起名次":"揭开两张榜单";
  };

  // These are simultaneous positions on the two local 24 fps edit maps.
  const previous = [
    [1143,"石门与绸带","旁白把赢车和结束旅程放在同一句话里。"],
    [1280,"列车经过","借路上的运动把解释延续到终点。"],
    [1404,"越线的截图","中文旁白开始接过当事人的感受。"],
    [1529,"手机信息页","说明那天为什么留下这张图。"],
    [1645,"窗前的背影","从车里的人转到观看的人。"],
    [1716,"键盘","打字预告下一步会发问。"],
    [1778,"并排的两扇窗","旁白先交代为什么请两边各自谈谈。"],
    [2074,"ChatGPT 一侧","作者到 01:26.571 才开始读首问的节选。"],
    [2224,"Gemini 一侧","换一个窗口，保留另一段读法。"]
  ];
  const controlTime=$("edit-time");
  const rails = [];
  const from = Number(controlTime.min);
  const to = Number(controlTime.max) + 1;
  function rail(el,starts) {
    const space = "http://www.w3.org/2000/svg";
    const blocks = starts.map((start,i)=>{
      const rect = document.createElementNS(space,"rect");
      rect.setAttribute("x",start-from);
      rect.setAttribute("y",4);
      rect.setAttribute("width",(starts[i+1]??to)-start-2);
      rect.setAttribute("height",26);
      el.append(rect);
      return rect;
    });
    const mark=document.createElementNS(space,"rect");
    for(const [name,val] of Object.entries({y:0,width:2.6,height:34,class:"seek"})) mark.setAttribute(name,val);
    el.append(mark);
    rails.push(frame=>{
      mark.setAttribute("x",frame-from);
      blocks.forEach((b,i)=>b.classList.toggle("current",frame>=starts[i] && frame<(starts[i+1]??to)));
    });
    function scrub(e) {
      const area = el.getBoundingClientRect();
      controlTime.value=from+Math.floor((e.clientX-area.left)*(to-from)/area.width);
      changeFrame();
    }
    el.onpointerdown=e=>{el.setPointerCapture(e.pointerId);scrub(e)};
    el.onpointermove=e=>{if(el.hasPointerCapture(e.pointerId))scrub(e)};
  }
  rail($("old-cuts"), previous.map(s=>s[0]));
  rail($("new-cuts"), shots.filter(s=>s.start_frame>=from && s.start_frame<to).map(s=>s.start_frame));
  function changeFrame() {
    const frame=Number(controlTime.value);
    rails.forEach(paint => paint(frame));
    const [,title,note]=previous.filter(s=>s[0]<=frame).at(-1);
    const live=shots.find(s=>s.start_frame<=frame && frame<s.end_frame);
    $("then").textContent=title;
    $("then-note").textContent=note;
    $("now").textContent=live.id+"　"+live.name;
    $("now-note").textContent=live.visual;
    const stamp=toTime(frame / fps)+"　·　帧 "+frame;
    $("edit-out").textContent=stamp;
    controlTime.setAttribute("aria-valuetext",stamp);
    for(const b of document.querySelectorAll("[data-frame]")) {
      b.setAttribute("aria-pressed",String(Number(b.dataset.frame)===live.start_frame));
    }
  }
  controlTime.oninput=changeFrame;
  for(const b of document.querySelectorAll("[data-frame]")) b.onclick=()=>{
    controlTime.value=b.dataset.frame;
    changeFrame();
  };
  changeFrame();

  const fields=["event","q-a","q-b","q-c"];
  for(const id of fields) $(id).oninput=()=>{
    $("note-copy").value="";
    $("note-copy").hidden=true;
    $("copy-state").textContent="";
  };
  $("copy-reflection").onclick = async () => {
    const memo="# 我的回问\n\n"+fields.map(id=>
      "## "+document.querySelector('label[for="'+id+'"]').textContent+"\n\n"+$(id).value.trim()
    ).join("\n\n");
    try {
      await navigator.clipboard.writeText(memo);
      $("copy-state").textContent="已复制 Markdown 回问卡。";
    } catch {
      $("note-copy").value=memo;
      $("note-copy").hidden=false;
      $("note-copy").select();
      $("copy-state").textContent="请手动复制选中的文字。";
    }
  };
  if (location.hash) requestAnimationFrame(follow);
})();
