// Optional viewing exercise. The film supplies the questions and the order of shots.
(() => {
  "use strict";
  const {title, prompt, steps, closing} = timeline.trail;
  const root = $("trail");
  function part(tag, id, label = "") {
    const node = text(tag, label);
    node.id = "trail-" + id;
    return node;
  }
  const head = part("div", "head");
  const share = part("button", "share", "复制练习链接");
  const status = part("p", "status");
  status.setAttribute("role", "status");
  const address = part("input", "address");
  address.setAttribute("aria-label", "练习链接");
  address.readOnly = true;
  address.hidden = true;
  head.append(text("span", "观看练习　/　先猜，再看线索"), share);
  const body = part("div", "body");
  const image = part("img", "still");
  image.loading = "lazy";
  const notes = part("div", "notes");
  const progress = part("p", "progress");
  const ask = part("h3", "ask");
  ask.tabIndex = -1;
  ask.setAttribute("aria-describedby", progress.id);
  const reveal = part("button", "reveal");
  const evidence = part("div", "evidence");
  evidence.setAttribute("aria-live", "polite");
  reveal.setAttribute("aria-controls", evidence.id);
  const answer = part("p", "answer");
  const shot = part("a", "shot");
  const end = part("p", "closing", closing);
  evidence.append(answer, shot, end);
  const controls = part("div", "controls");
  const prev = part("button", "prev", "← 上一步");
  const next = part("button", "next", "下一步 →");
  const restart = part("button", "restart", "从头再看");
  controls.append(prev, next, restart);
  notes.append(progress, ask, reveal, evidence, controls);
  body.append(image, notes);
  root.tabIndex = -1;
  root.append(head, status, address, part("h2", "title", title), part("p", "prompt", prompt), body);

  // Track progress by step, not by shot. A second look at one frame can pose a new question.
  let index = 0;
  const opened = new Set();
  function disclose(show) {
    if (show) opened.add(index);
    else opened.delete(index);
    const last = index === steps.length - 1;
    reveal.setAttribute("aria-expanded", String(show));
    reveal.textContent = show ? "收起线索" : "揭示线索";
    answer.textContent = show ? steps[index].reveal : "";
    answer.hidden = shot.hidden = !show;
    end.hidden = restart.hidden = !show || !last;
    next.hidden = !show || last;
  }
  function display(i, focus = true) {
    index = i;
    const step = steps[i];
    const s = shots[byId(step.shot)];
    image.alt = s.name;
    image.src = "images/" + s.id + ".webp";
    progress.textContent = "第 " + (i+1) + " / " + steps.length + " 步　·　" + s.id + "　" + toTime(s.start_frame/fps);
    ask.textContent = step.ask;
    shot.href = "#" + s.id;
    shot.textContent = "回看 " + s.id + " 的画面、声音与切点 ↑";
    prev.hidden = i === 0;
    disclose(opened.has(i));
    if (focus) {
      ask.focus({preventScroll: true});
      body.scrollIntoView({block: "start"});
    }
  }
  reveal.onclick = () => disclose(!opened.has(index));
  prev.onclick = () => display(index - 1);
  next.onclick = () => display(index + 1);
  restart.onclick = () => { opened.clear(); display(0); };
  shot.onclick = e => {
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    // The viewer handles changed hashes. Following the same hash fires no hashchange.
    if (location.hash === shot.hash) select(byId(steps[index].shot), false);
    $("top").scrollIntoView();
    $("enlarge").focus({preventScroll: true});
  };
  root.addEventListener("keydown", e => {
    // Keep the viewer's global shortcuts from changing the shot behind this exercise.
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") e.stopPropagation();
  });
  share.onclick = async () => {
    const url = new URL(location.href);
    url.search = "";
    url.hash = "trail";
    address.hidden = true;
    try {
      await navigator.clipboard.writeText(url.href);
      status.textContent = "已复制练习链接。";
    } catch {
      address.value = url.href;
      address.hidden = false;
      address.select();
      status.textContent = "请手动复制选中的链接。";
    }
  };
  display(0, false);
  if (location.hash === "#trail") root.scrollIntoView();
})();
