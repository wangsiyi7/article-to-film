"""Offline conversation reader. All supplied text stays in escaped HTML text nodes.

Call render({source_id: {"platform": ..., "title": ..., "prompt": ...,
                         "answer": ...}}, title="项目资料") to get a standalone page.
Use #SRC01 to read the source and #SRC01-answer for its reply.
Render author and model text separately; pair only explicitly linked sources.
No filesystem access, dependencies, service, or browser storage required.
"""
from __future__ import annotations

from base64 import b64encode
from hashlib import sha256
from html import escape
import re

def _text(value):
    if value is None:
        return ""
    if isinstance(value, dict):
        for name in ("text", "body", "content", "raw"):
            if name in value:
                return _text(value[name])
    if isinstance(value, (list, tuple)):
        return "\n".join(map(_text, value))
    return str(value)

def _esc(value):
    return escape(_text(value), quote=True).replace("\r", "&#13;")

def _short(text):
    s = " ".join(text.split())
    return s[:25] + ("…" if len(s)>25 else "")

def _group(data):
    # Pair only explicitly linked records. Group order is set by the project.
    used=set()
    for k,entry in sorted(data.items(),key=lambda item:item[1].get("order",1000000)):
        if k in used:continue
        peer=entry.get("pair")
        pair=(k,)
        if peer in data and peer != k and peer not in used and data[peer].get("pair")==k:pair=(k,peer)
        used.update(pair)
        yield pair, entry.get("title") or _short(entry.get("prompt","")) or k

def _hash(text):
    return b64encode(sha256(text.encode("utf-8")).digest()).decode("ascii")

def _copy(label):
    return ('<button type="button" class="copy requires-js" aria-label="复制'
            + _esc(label) + '"><svg width="15" height="15" viewBox="0 0 20 20" '
            'fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">'
            '<rect x="7" y="6" width="10" height="12" rx="2"/>'
            '<path d="M4 14H3a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1h8a1 1 0 0 1 1 1v.8"/>'
            '</svg>复制</button>')

def _badge(code):
    return '<b class="code">'+_esc(code)+'</b>'

def _answer(key, entry, anchor):
    body = entry["answer"]
    title = entry["platform"]
    no_answer = '<p class="muted">此条资料没有附带回答。</p>'
    source = f'<p class="raw reply">{_esc(body)}</p>' if body else no_answer
    return (
        f'<details class="reply-block" id="{anchor}-answer">'
        f'<summary>{_badge(key)}<span>{_esc(title)} 的回答</span>'
        '<span class="arrow" aria-hidden="true"></span></summary>'
        '<div class="item answer-item">'
        + (f'<div class="sub"><span>{len(body):,} 字符</span>'
           + _copy(key+" 回答") + '</div>' if body else "")
        + source + '</div></details>'
    )

def _question(key, entry, anchor, tag="", alias="", extra=""):
    return (
        f'<div class="item question" id="{anchor}">'
        + (f'<span id="{alias}" class="alias"></span>' if alias else "")
        + '<div class="sub"><span class="label">'+_badge(key) + tag
        + f'<span>{_esc(entry["platform"])} · 提问原文</span></span>'
        + _copy(key+" 提问")+'</div>'
        + f'<p class="raw prompt">{_esc(entry["prompt"])}</p>'
        + extra+'</div>'
    )

def _chapter(pair, caption, n, data, anchors):
    left = pair[0]
    right = pair[1] if len(pair)>1 else None
    chapter = f"part{n:02}"
    a = data[left]["prompt"]
    b = data[right]["prompt"] if right else None
    if right and a == b:
        label = "两端文字相同"
        questions = _question(left,
            dict(data[left], platform=data[left]["platform"]+" / "+data[right]["platform"]),
            anchors[left], _badge(right), anchors[right])
    elif right and re.sub(r"\s", "", a) == re.sub(r"\s", "", b):
        label = "仅空白不同"
        questions = _question(left, data[left], anchors[left]) + (
            f'<details class="variant"><summary><span class="arrow" aria-hidden="true"></span>'
            f'查看 {_esc(right)} 的原有空格与换行</summary>'
            + _question(right, data[right], anchors[right]) + '</details>')
    else:
        label = "两版各有措辞" if right else "单独一问"
        questions = "".join(_question(k, data[k], anchors[k]) for k in pair)
    answers = "".join(_answer(k, data[k], anchors[k]) for k in pair)
    ids = " · ".join(pair)
    both = ('<button class="both requires-js" aria-pressed="false" type="button">对读两份回答</button>' if right else '')
    return (
        f'<section id="{chapter}" data-group="{n}" aria-labelledby="{chapter}-head">'
        f'<div class="section-line"><span>{n:02} &nbsp; / &nbsp; {_esc(ids)}</span>'
        f'<span class="variant-label">{label}</span></div>'
        f'<h2 id="{chapter}-head">{_esc(caption)}</h2>'
        f'{questions}{both}<div class="answers">{answers}</div></section>'
    )

def render(data: dict, title="项目资料") -> str:
    """Generate a standalone, printable, searchable UTF-8 HTML document."""
    if not isinstance(data, dict):
        raise TypeError("Reader expects a dictionary keyed by source ID.")
    items, anchors, seen = {}, {}, set()
    for k, v in data.items():
        key = str(k)
        if key in items:
            raise ValueError("Duplicate source ID")
        row = v if isinstance(v, dict) else dict(prompt=v)
        items[key] = {
            "platform": _text(row.get("platform") or row.get("source") or "记录"),
            "prompt": _text(row.get("prompt",row.get("text",row.get("content","")))),
            "answer": _text(row.get("answer",row.get("response",""))),
            "title": _text(row.get("title")),
            "order": row.get("order",1000000) if isinstance(row.get("order"),int) else 1000000,
            "pair":_text(row.get("pair")),
        }
        # Never put source keys into IDs without checking them first.
        aid = key if re.fullmatch(r"[\w-]{1,128}",key) and key not in ("search","reading","clear","nav","jump","status") else f"s{len(items)}"
        while aid in seen or (aid+"-answer") in seen:
            aid = "s"+aid
        anchors[key] = aid
        seen.update((aid, aid+"-answer"))
    groups = list(_group(items))
    nav, mobile, sections = [], [], []
    for i,(pair,caption) in enumerate(groups,1):
        nav.append(f'<a href="#part{i:02}" data-nav="{i}"><span>{i:02}</span>'
                   f'<span>{_esc(caption)}</span></a>')
        mobile.append(f'<option value="part{i:02}">{i:02}　{_esc(caption)}</option>')
        sections.append(_chapter(pair,caption,i,items,anchors))
    count = len(items)
    grouped = len(groups)
    summary = f"{count} 条提问　{grouped} 组记录"
    if any(len(p)>1 for p,c in groups):
        note = "同题并列，编号沿用各平台的先后顺序。组标题为编者所加，展开可读对应回答。"
    else:
        note = "按资料顺序列出。展开每条记录即可阅读对应回答。"
    head = _esc(title)
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        f'style-src \'sha256-{_hash(_CSS)}\'; script-src \'sha256-{_hash(_JS)}\'; '
        'base-uri \'none\'; form-action \'none\'; object-src \'none\'">'
        f'<title>{head} · 对话原录</title><style>{_CSS}</style></head>'
        '<body><a class="skip" href="#reading">跳到原文</a><div class="wrap">'
        '<aside><div class="side"><header><div class="brand">'
        '<svg width="28" height="28" viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-linecap="round" stroke-linejoin="round" stroke-width="2.8" aria-hidden="true">'
        '<path d="M16 4a12 12 0 1 1-9 4M21 1.9 16 4l4.5 4.2"/></svg>'
        f'<h1>{head}</h1></div><div class="subtitle">对话原录</div></header>'
        f'<p class="meta">{summary}</p><nav aria-label="按问题浏览">{"".join(nav)}</nav>'
        '<a class="to-top" href="#reading">回到开头 ↑</a></div></aside>'
        '<main id="reading" tabindex="-1"><div class="toolbar requires-js">'
        '<div class="search"><svg width="17" height="17" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true">'
        '<circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg>'
        '<input id="search" type="search" autocomplete="off" aria-label="搜索原话、回答或编号" '
        'placeholder="搜索原话、回答或编号"><button id="clear" type="button" hidden '
        'aria-label="清除搜索">×</button></div>'
        '<button type="button" class="expand" aria-pressed="false">展开全部回答</button>'
        '<select class="jump" aria-label="跳到指定问题"><option value="">按问题跳转</option>'
        + "".join(mobile) + '</select>'
        '<div class="results" hidden><span id="found" role="status"></span>'
        '<button type="button" id="prev" aria-label="上一处匹配">上一处 ↑</button>'
        '<button type="button" id="next" aria-label="下一处匹配">下一处 ↓</button></div>'
        '</div><div class="intro"><p>'+note+'</p></div>'
        + ("".join(sections) or '<p class="intro">当前没有可读记录。</p>')
        + '<p id="empty" hidden>没有匹配的记录。可以缩短关键词，或清除搜索。</p>'
        '<footer>对话原录　/　'+summary+'<a href="#reading">回到开头 ↑</a></footer>'
        '</main></div><div class="notice" role="status" hidden></div>'
        f'<script>{_JS}</script></body></html>'
    )

_CSS = r"""
:root{color-scheme:light dark;--paper:#faf9f5;--ink:#1d2b29;--sub:#53635f;--line:#d8ddd7;
 --teal:#096757;--soft:#e4efe8;--chip:#ebece6;--mark:#ffe8a3;--selected:#ffb868;
 --serif:"Noto Serif SC","Songti SC","Source Han Serif SC","STSong","SimSun",serif;
 --sans:system-ui,-apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
 --mono:ui-monospace,"SFMono-Regular",Consolas,monospace;--offset:82px}
@media(prefers-color-scheme:dark){:root{--paper:#171d1c;--ink:#e8ece4;--sub:#abbdb6;--line:#3b4945;
 --teal:#85d5bf;--soft:#243b35;--chip:#2a3431;--mark:#60491c;--selected:#8b511e}}
*{box-sizing:border-box}body,h1,h2,p{margin:0}html{background:var(--paper);scroll-padding-top:var(--offset)}
body{color:var(--ink);background:var(--paper);font:1rem/1.66 var(--sans);text-rendering:optimizeLegibility;
 -webkit-text-size-adjust:100%;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
::selection{background:var(--soft);color:var(--ink)}
[hidden],.requires-js{display:none!important}html.js .requires-js:not([hidden]){display:flex!important}
a,summary,button,input,select{-webkit-tap-highlight-color:transparent}
a{color:var(--teal);text-underline-offset:4px}
a:hover{text-decoration-thickness:2px}button,select,input{font:inherit;color:inherit;outline-offset:3px}
button,summary,select{cursor:pointer}button{display:inline-flex;align-items:center;justify-content:center;gap:6px;
 border:0;background:transparent;min-height:40px;border-radius:7px;padding:4px 10px;color:var(--teal);
 font-weight:550;white-space:nowrap;transition:background .14s ease-out,transform .12s ease-out}
button:active{transform:scale(.97);background:var(--chip)}
:focus-visible{outline:2px solid var(--teal);outline-offset:3px;border-radius:5px}
.skip{position:absolute;top:-200px;left:12px;padding:12px;background:var(--paper);z-index:20}
.skip:focus{top:14px}.wrap{width:min(100%,1420px);margin:auto;display:grid;min-width:0;
 grid-template-columns:clamp(216px,21vw,285px) minmax(0,1fr);gap:clamp(30px,4.8vw,88px);
 padding:0 clamp(20px,4vw,72px)}
aside{min-width:0;border-right:1px solid var(--line)}.side{position:sticky;top:0;
 padding:40px 18px 28px 0;max-height:100dvh;overflow:auto;scrollbar-width:thin}
header,.brand,.toolbar,.search,.sub,.section-line,.label,.results,footer{display:flex;align-items:center}
header,.brand{gap:10px}.brand svg,.code{color:var(--teal);flex-shrink:0}
h1{font:700 clamp(1.4rem,2.2vw,2rem)/1.4 var(--serif);letter-spacing:.03em}
.subtitle{font-size:.78rem;color:var(--sub);letter-spacing:.1em;flex-shrink:0;padding-top:5px}
.meta{font:normal .81rem/1.65 var(--sans);color:var(--sub);padding:10px 0 27px 2px}
nav{display:grid;gap:5px}nav a{display:grid;align-items:baseline;grid-template-columns:25px 1fr;gap:7px;
 color:var(--sub);padding:10px 10px 10px 9px;min-height:44px;text-decoration:none;
 font-size:.885rem;line-height:1.65;border-radius:6px;transition:background .12s}
nav a span:first-child{font:normal .79rem var(--mono);color:var(--teal)}
nav a[aria-current]{background:var(--soft);color:var(--teal);font-weight:650}
.to-top{display:inline-flex;margin-top:25px;padding:10px;font-size:.83rem;text-decoration:none}
main{min-width:0;outline:0}.toolbar{position:sticky;top:0;z-index:5;flex-wrap:wrap;
 padding:22px 0 14px;gap:12px;background:var(--paper);justify-content:space-between;font-size:.9rem}
.search{gap:8px;min-width:0;flex:1 1 0%;max-width:28rem;padding:0 10px 0 14px;
 color:var(--sub);border:1px solid var(--line);border-radius:9px;background:var(--paper)}
.search:focus-within{outline:2px solid var(--teal);outline-offset:2px}
.search input{flex:1 1 0%;min-width:0;line-height:42px;padding:0;background:transparent;border:0;
 color:var(--ink);font-size:1rem;outline:0;appearance:none}
.search input::-webkit-search-cancel-button{display:none}
input::placeholder{color:var(--sub);font-size:.89rem;opacity:1}.search svg{flex-shrink:0}
#clear{width:34px;font-size:1.25rem;padding:0}
.expand{background:var(--soft);min-height:44px;padding-inline:16px}.jump{display:none}
.results{flex:1 0 100%;gap:8px;color:var(--sub);font-size:.83rem;flex-wrap:wrap}
.results span{margin-right:auto}.results button{min-height:36px;padding:0 8px}
.intro{font-size:.85rem;color:var(--sub);line-height:1.8;padding:3px 0 20px;max-width:50rem}
section{border-top:1px solid var(--line);padding-block:34px 36px;position:relative;min-width:0}
.section-line{gap:10px;flex-wrap:wrap;font:600 .8rem/1.6 var(--mono);letter-spacing:.05em;color:var(--teal)}
.variant-label{font:400 .77rem/1.55 var(--sans);color:var(--sub);letter-spacing:.03em}
h2{font:650 clamp(1.34rem,2vw,1.73rem)/1.53 var(--serif);letter-spacing:.015em;
 margin:6px 0 16px;text-wrap:pretty}
.sub,.label{gap:8px;color:var(--sub);font-size:.82rem;min-width:0}
.sub{justify-content:space-between}.label{flex-wrap:wrap;gap:4px 8px}
.code{font:600 .818rem/1.46 var(--mono);letter-spacing:.04em}
.copy{font-size:.81rem;padding:4px 7px;flex-shrink:0}
.question{max-width:51rem;padding:0 0 14px 18px;border-left:2px solid var(--line);margin-block:8px}
.question:target,.reply-block:target,.question:has(:target){border-color:var(--teal)}
.raw{white-space:pre-wrap;tab-size:4;word-break:normal;line-break:auto;
 user-select:text;overflow-wrap:anywhere;hyphens:none;font-weight:400}
.prompt{font-size:clamp(1.02rem,.4vw + .84rem,1.13rem);line-height:1.97;letter-spacing:.01em}
.reply{font-size:1rem;line-height:1.9}.alias{display:block;height:0}
details,summary,.item{min-width:0}
summary{list-style:none;display:flex;gap:9px;align-items:center;padding:10px 2px;
 color:var(--teal);background:var(--paper);font-size:.925rem;min-height:46px;
 font-weight:590;transition:color .14s}
summary::-webkit-details-marker{display:none}
.arrow{height:8px;width:8px;flex-shrink:0;border:solid currentColor;border-width:0 1.6px 1.6px 0;
 transform:translateY(-1px) rotate(45deg);transition:transform .16s}
details[open]>summary>.arrow{transform:translateY(2px) rotate(-135deg)}
.variant>summary{font-size:.82rem;font-weight:460;gap:12px;padding-left:5px}
.both{font-size:.82rem;color:var(--teal);background:var(--soft);margin-top:14px;padding:5px 12px;min-height:42px}
.answers{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 30px;
 margin-top:16px;align-items:start}
.reply-block{border-top:1px solid var(--line)}
.reply-block:only-child,.answers:has(.reply-block[open]):not(:has(.reply-block[open]~.reply-block[open])) .reply-block[open]{grid-column:1/-1}
.answers:has(.reply-block[open]):not(:has(.reply-block[open]~.reply-block[open])) .reply-block:not([open]){grid-column:1/-1}
.reply-block>summary{padding:13px 9px 13px 1px}
.reply-block>summary>.arrow{margin-left:auto}
.reply-block[open]>summary{position:sticky;top:var(--offset);z-index:2;box-shadow:0 1px var(--line)}
.answer-item{padding-block:10px 20px;max-width:51rem}.answer-item .sub{padding-bottom:10px}
.reply-block .code{color:var(--sub)}.muted,#empty{color:var(--sub);padding:40px 0}
footer{border-top:1px solid var(--line);padding:23px 0 42px;gap:10px;flex-wrap:wrap;
 justify-content:space-between;font-size:.82rem;color:var(--sub)}
mark{color:var(--ink);background:var(--mark);border-radius:3px;scroll-margin-top:68px}
mark.hit{background:var(--selected);outline:1.5px solid var(--ink)}
.notice{position:fixed;bottom:1rem;left:50%;transform:translateX(-50%);font-size:.86rem;
 max-width:90%;width:max-content;background:var(--ink);color:var(--paper);padding:10px 16px;border-radius:9px;z-index:20}
@media(hover:hover){nav a:hover,button:hover,.expand:hover{background:var(--chip)}
 summary:hover{color:var(--ink)}}
@media(max-width:1120px){.wrap{gap:32px;grid-template-columns:213px minmax(0,1fr)}
 .answers{column-gap:24px}}
@media(max-width:980px){.wrap{display:block;max-width:860px;margin-inline:auto}
 aside{border:0}.side{position:relative;padding:25px 0 4px;display:flex;align-items:center;
 justify-content:space-between;gap:12px;flex-wrap:wrap;max-height:none}
 .meta{padding:0}nav,.to-top{display:none}.jump{display:block;padding:8px 5px;
 font-size:.9rem;min-height:44px;max-width:160px;border:1px solid var(--line);
 color:var(--teal);background:var(--paper);border-radius:7px}
 .toolbar{gap:8px;padding-block:15px 12px}.search{max-width:none}
 .prompt{font-size:1.07rem}.answers{column-gap:22px}
}
@media(max-width:730px){.answers{grid-template-columns:minmax(0,1fr)}
 .wrap{padding-inline:max(env(safe-area-inset-left),18px) max(env(safe-area-inset-right),18px)}
 .question{padding-left:12px}section{padding-block:23px 25px}
 .toolbar{gap:8px}.search{flex:1 1 100%}.jump{order:1;flex:1 1 0%;max-width:none;min-width:0}
 .expand{order:2;padding-inline:12px}.results{order:3;gap:0}
 .results button{font-size:.79rem}.answers{margin-top:8px}
 .copy{min-height:44px}.prompt{font-size:1.025rem;line-height:1.92}
 .side{gap:3px 11px}.meta{font-size:.77rem}.label{font-size:.78rem}
 .intro{padding-bottom:10px}
}
@media(max-height:540px){.toolbar{position:relative}.reply-block[open]>summary{top:0}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{transition:none!important;scroll-behavior:auto!important}}
@media(forced-colors:active){button,select,input{outline:1px solid ButtonText}
 nav a[aria-current],mark{outline:2px solid Highlight}mark.hit{background:Highlight;color:HighlightText}}
@media print{html{color-scheme:light}.wrap{display:block;width:100%;padding:0}
 aside{border:0}.side{position:relative;padding:0;max-height:none}
 nav,.to-top,.notice,.skip,footer a,html.js .requires-js:not([hidden]){display:none!important}
 .answers{display:block}.reply-block[open]>summary{position:static}
 details:not([open]){display:none}.raw{font-size:10.5pt;line-height:1.7}h2{font-size:16pt}
 section{padding:12pt 0}h2,.sub,summary,.section-line{break-after:avoid}
}
"""
_JS = r"""
(()=>{
'use strict';
const $=(s,p=document)=>p.querySelector(s);
const all=(s,p=document)=>Array.from(p.querySelectorAll(s));
const el=document.documentElement;
const bar=$('.toolbar'), input=$('#search'), output=$('#found'), results=$('.results');
const nav=all('nav a'), chapters=all('section'), jump=$('.jump'), expand=$('.expand');
const q=all('.raw,h2,.section-line>span:first-child');
const text=new Map(q.map(p=>[p,p.textContent]));
const fields=all('details');
const visibleReplies=()=>all('section:not([hidden]) .reply-block');
let found=[], current=-1, saved=null, scrollGuard=false, busy=false, clearNotice;
el.classList.add('js');
const shortScreen=()=>window.matchMedia('(max-height:540px)').matches;
function measure(){
 const offset=shortScreen()?0:bar.offsetHeight;
 el.style.setProperty('--offset',offset+'px');
}
function announce(msg){
 const p=$('.notice');
 p.textContent=msg;
 p.hidden=false;
 clearTimeout(clearNotice);
 clearNotice=setTimeout(()=>p.hidden=true,2400);
}
function updateNav(){
 busy=false;
 const sections=chapters.filter(c=>!c.hidden);
 let active=sections[0];
 for(const c of sections){
  if(c.getBoundingClientRect().top>Math.max(0,bar.getBoundingClientRect().bottom)+28) break;
  active=c;
 }
 for(const link of nav){
  if(active&&link.hash==='#'+active.id)link.setAttribute('aria-current','location');
  else link.removeAttribute('aria-current');
 }
 if(jump!==document.activeElement&&active)jump.value=active.id;
}
function scheduleNav(){if(!busy){busy=true;requestAnimationFrame(updateNav)}}
function sync(){
 const shown=visibleReplies();
 const open=shown.length>0&&shown.every(v=>v.open);
 expand.textContent=open?'收起全部回答':'展开全部回答';
 expand.setAttribute('aria-pressed',String(open));
 expand.disabled=!shown.length;
 all('.both').forEach(btn=>{
  const pair=all('.reply-block',btn.closest('section'));
  const on=pair.every(b=>b.open);
  btn.textContent=on?'收起两份回答':'对读两份回答';
  btn.setAttribute('aria-pressed',String(on));
 });
 scheduleNav();
}
function expose(node){
 let root=node;
 while(root){
  const d=root.closest('details');
  if(!d)break;
  d.open=true;
  root=d.parentElement;
 }
}
function navigate(){
 let anchor;try{anchor=decodeURIComponent(location.hash.slice(1))}catch{anchor=location.hash.slice(1)}
 const target=document.getElementById(anchor);
 if(!target)return;
 if(target.closest('section[hidden]')){
  input.value='';
  filter(false);
 }
 if(!target.matches('section'))expose(target);
 measure();sync();
 target.scrollIntoView({block:'start'});
}
jump.addEventListener('change',()=>{
 if(jump.value){
  if(location.hash==='#'+jump.value)navigate();
  else location.hash=jump.value;
 }
 jump.blur();
});
window.addEventListener('hashchange',navigate);
window.addEventListener('scroll',scheduleNav,{passive:true});
window.addEventListener('resize',()=>{measure();scheduleNav()});
if('ResizeObserver' in window)new ResizeObserver(()=>{measure();scheduleNav()}).observe(bar);
for(const f of fields){
 f.addEventListener('toggle',sync);
 $('summary',f).addEventListener('click',()=>{
  if(f.open&&f.getBoundingClientRect().top<(shortScreen()?0:bar.offsetHeight)-2){
   requestAnimationFrame(()=>f.scrollIntoView({block:'start'}));
  }
 });
}
expand.addEventListener('click',()=>{
 const list=visibleReplies();
 const show=!list.every(t=>t.open);
 for(const d of list)d.open=show;
 sync();
 if(!show && !input.value) {
  const active=$('nav a[aria-current]');
  const part=active&&document.getElementById(active.hash.slice(1));
  if(part)part.scrollIntoView({block:'start'});
 }
});
for(const btn of all('.both')){
 btn.addEventListener('click',()=>{
  const group=all('.reply-block',btn.closest('section'));
  const show=!group.every(t=>t.open);
  for(const d of group)d.open=show;
  sync();
  if(show&&group.length)group[0].scrollIntoView({block:'start'});
 });
}
for(const btn of all('.copy')){
 btn.addEventListener('click',async()=>{
  const p=$('.raw',btn.closest('.item'));
  const raw=text.get(p);
  try{
   await navigator.clipboard.writeText(raw);
   announce('已复制原文');
  }catch(e){
   const sel=window.getSelection(),range=document.createRange();
   range.selectNodeContents(p);sel.removeAllRanges();sel.addRange(range);
   let ok=false;
   try{ok=document.execCommand('copy')}catch(err){}
   if(ok)sel.removeAllRanges();
   announce(ok?'已复制原文':'已选中原文，请按 Ctrl+C 或使用复制菜单');
  }
 });
}
function showHit(index,scroll=true){
 if(!found.length){output.textContent='没有匹配';return}
 if(current>=0)found[current].classList.remove('hit');
 current=(index+found.length)%found.length;
 const target=found[current];
 expose(target);
 target.classList.add('hit');
 const area=target.closest('.reply-block')?'回答':target.closest('.question')?'提问':'标题';
 output.textContent=area+'　'+(current+1)+' / '+found.length;
 measure();
 if(scroll)target.scrollIntoView({block:'center'});
}
function filter(scroll=true){
 const needle=input.value.trim();
 const match=needle?new RegExp(needle.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),'giu'):null;
 if(!saved&&needle)saved=fields.map(f=>f.open);
 if(saved)fields.forEach((f,i)=>f.open=saved[i]);
 if(!needle)saved=null;
 found=[];current=-1;
 const matches=new Set();
 for(const p of q){
  const raw=text.get(p);
  if(p.childElementCount)p.textContent=raw;
  if(!match)continue;
  match.lastIndex=0;
  let m=match.exec(raw);
  if(!m)continue;
  const group=p.closest('section');
  matches.add(group);
  const frag=document.createDocumentFragment();
  let pos=0;
  for(;m;m=match.exec(raw)){
   const at=m.index;
   frag.append(document.createTextNode(raw.slice(pos,at)));
   const mark=document.createElement('mark');
   mark.textContent=m[0];
   found.push(mark);
   frag.append(mark);
   pos=at+m[0].length;
  }
  frag.append(document.createTextNode(raw.slice(pos)));
  p.replaceChildren(frag);
 }
 chapters.forEach((c,i)=>{
  c.hidden=!!needle&&!matches.has(c);
  nav[i].hidden=c.hidden;
  jump.options[i+1].hidden=c.hidden;
 });
 $('#clear').hidden=!input.value;
 $('#empty').hidden=!needle||!!found.length;
 results.hidden=!needle;
 $('#prev').hidden=$('#next').hidden=found.length<2;
 if(needle)showHit(0,scroll);
 if(scroll&&(!needle||!found.length))window.scrollTo(0,0);
 measure();sync();
}
$('#prev').addEventListener('click',()=>showHit(current-1));
$('#next').addEventListener('click',()=>showHit(current+1));
$('#clear').addEventListener('click',()=>{input.value='';filter();input.focus()});
let composing=false;
input.addEventListener('compositionstart',()=>composing=true);
input.addEventListener('compositionend',()=>{composing=false;filter()});
input.addEventListener('input',()=>{if(!composing)filter()});
input.addEventListener('keydown',e=>{
 if(e.isComposing||composing)return;
 if(e.key==='Enter'){e.preventDefault();showHit(current+(e.shiftKey?-1:1))}
 else if(e.key==='Escape'){e.preventDefault();input.value='';filter()}
});
measure();sync();
if(location.hash)navigate();
})();
"""
