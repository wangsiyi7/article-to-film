"""Local, append-only task events for Triad Desk. Python 3.13+ on Windows.

No model-generated instruction is interpreted. The board is a single JSON
snapshot and its event log. All clients use this module for writes. Actor
names describe local collaborators, not authenticated identities.
"""
from __future__ import annotations

import datetime as dt
import json
import msvcrt
import os
from pathlib import Path
import re
import stat
import threading
import time
import uuid
from contextlib import contextmanager
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[2]
ACTORS = ("作者", "Codex", "Antigravity", "Gemini")
ACTIONS = ("note", "start", "submit", "reopen", "approve", "block")
STATUSES = ("todo", "doing", "review", "blocked", "done")
_FIELDS = ("project_id", "id", "rev", "actor", "task", "action", "text", "sources")
_TRANSITIONS = {
    "start": ({"todo", "blocked"}, "doing"),
    "submit": ({"doing"}, "review"),
    "approve": ({"review"}, "done"),
    "reopen": ({"review", "done"}, "todo"),
    "block": ({"todo", "doing"}, "blocked"),
}
_MUTEX = threading.RLock()
_TIMEOUT = 8.0


class BoardError(ValueError):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code, self.status = code, status

    def as_dict(self):
        return {"code": self.code, "message": str(self), "status": self.status}


def _require(ok, code, message, status=400):
    if not ok:
        raise BoardError(code, message, status)


def _safe(p, base=None):
    """Refuse UNC, path traversal, device/stream paths and reparse points."""
    p = Path(p)
    _require(p.is_absolute() and p.drive.upper() == "D:" and
             all(i not in (".", "..") and not i.endswith((" ", ".")) and
                 ":" not in i and not os.path.isreserved(i)
                 for i in p.parts[1:]) and
             (base is None or p.is_relative_to(base)),
             "unsafe_path", "路径必须位于本地 D 盘的项目目录内。", 403)
    for node in (*reversed(p.parents), p):
        try:
            st = node.lstat()
        except FileNotFoundError:
            continue
        _require(not (st.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT),
                 "unsafe_path", "路径不能经过链接或重解析点。", 403)
    _require(p.resolve() == p, "unsafe_path", "目标路径解析不一致。", 403)
    return p


def _root(root):
    selected = os.environ.get("TRIAD_PROJECT_ROOT", ROOT) if root is None else root
    base = _safe(selected)
    _require(base.is_dir() and base.parent != base, "invalid_root",
             "请指定 D 盘上存在的项目目录。")
    return base


def _no_duplicates(pairs):
    out = {}
    for k, v in pairs:
        _require(k not in out, "duplicate_field", "JSON 含重复字段。")
        out[k] = v
    return out


def _bad_number(_):
    raise BoardError("invalid_json", "JSON 含无效数字。")


def _read(base, p, max_bytes=None):
    p = _safe(p, base)
    _require(p.is_file(), "missing_file", "未找到所需的 JSON 文件。", 404)
    _require(p.stat().st_nlink == 1, "unsafe_path", "不能读取硬链接。", 403)
    if max_bytes is not None:
        _require(p.stat().st_size <= max_bytes, "file_too_large", "事件文件过大。", 413)
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"),
                          object_pairs_hook=_no_duplicates, parse_constant=_bad_number)
    except BoardError:
        raise
    except (ValueError, RecursionError) as e:
        raise BoardError("invalid_json", "需要有效的 UTF-8 JSON。") from e


@contextmanager
def _lock(base, create=False):
    folder = _safe(base / "任务", base)
    if create:
        folder.mkdir(exist_ok=True)
    _require(folder.is_dir(), "not_initialized", "尚未初始化任务。", 404)
    lockfile = _safe(folder / ".board.lock", base)
    if lockfile.exists():_require(lockfile.is_file() and lockfile.stat().st_nlink==1,"unsafe_path","任务锁文件路径异常。",403)
    with _MUTEX, lockfile.open("a+b") as lock:
        end = time.monotonic() + _TIMEOUT
        lock.seek(0)
        while True:
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError as e:
                if time.monotonic() >= end:
                    raise BoardError("busy", "另一端仍在写入，请刷新后重试。", 503) from e
                time.sleep(0.035)
        try:
            yield _safe(folder / "board.json", base)
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def _save(base, p, data, *, first=False):
    try:
        raw = (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) +
               "\n").encode("utf-8")
    except (ValueError, TypeError, RecursionError) as e:
        raise BoardError("invalid_json", "看板需要可编码为 UTF-8 的 JSON 数据。") from e
    tmp = _safe(p.with_name(f".board-{uuid.uuid4().hex}.tmp"), base)
    with tmp.open("xb") as f:
        try:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            _safe(tmp, base).unlink(missing_ok=True)
            raise
    try:
        # Windows rename refuses an existing destination during initialization.
        commit = os.rename if first else os.replace
        for attempt in range(6):
            try:
                commit(_safe(tmp, base), _safe(p, base))
                return
            except PermissionError:
                if attempt == 5:
                    raise
                time.sleep(0.025 * (attempt + 1))
    finally:
        if tmp.exists():
            _safe(tmp, base).unlink(missing_ok=True)


def _revision(v):
    _require(type(v) is int and 0 <= v < 2**53-1, "invalid_rev",
             "rev 必须是非负安全整数。")


def _name(v):
    return (isinstance(v, str) and bool(re.fullmatch(r"[\w-][\w.-]{0,127}", v))
            and ".." not in v)


def _source_id(v):
    return isinstance(v, str) and bool(re.fullmatch(r"[\w-]{1,128}", v))


def _sources(values):
    _require(isinstance(values, list) and all(_source_id(s) for s in values) and
             len(values) == len(set(values)), "invalid_sources",
             "sources 应为不重复的对话编号数组，允许字母、数字、下划线和连字符。")


def _event(payload):
    _require(isinstance(payload, dict) and set(payload) == set(_FIELDS), "invalid_fields",
             "事件只允许且必须包括 project_id、id、rev、actor、task、action、text、sources。")
    _require(_name(payload["project_id"]),"invalid_project","必须提供当前项目编号。")
    _require(_name(payload["id"]) and _name(payload["task"]), "invalid_id",
             "事件与任务编号仅允许字母、数字、句点、下划线及连字符，最多 128 字。")
    _revision(payload["rev"])
    _require(payload["actor"] in ACTORS and payload["action"] in ACTIONS, "invalid_actor_action",
             "请核对参与人和操作名。")
    text = payload["text"]
    _require(isinstance(text, str) and len(text) <= 6000 and "\x00" not in text,
             "invalid_text", "正文应为字符串，不超过 6000 字。")
    _sources(payload["sources"])
    if payload["action"] == "submit":
        _require(text.strip() and payload["sources"], "missing_evidence",
                 "提交需填写说明，并附上至少一个对话编号。")
    if payload["action"] == "note":
        _require(text.strip(), "empty_note", "留言不可为空。")
    return {k: deepcopy(payload[k]) for k in _FIELDS}


def _validate(board):
    _require(isinstance(board, dict) and
             all(isinstance(board.get(k), str) for k in ("title", "brief", "stage")) and
             isinstance(board.get("tasks"), list) and isinstance(board.get("events"), list),
             "invalid_board", "看板需含 title、brief、stage、rev、tasks 和 events。")
    _revision(board.get("rev"))
    tasks = {}
    for task in board["tasks"]:
        _require(isinstance(task, dict) and _name(task.get("id")) and
                 task["id"] not in tasks and task.get("owner") in ACTORS and
                 task.get("status") in STATUSES and
                 all(isinstance(task.get(k), str) for k in ("title", "description")) and
                 isinstance(task.get("depends"), list) and all(_name(d) for d in task["depends"]),
                 "invalid_task", "任务编号重复或任务字段无效。")
        _sources(task.get("sources"))
        tasks[task["id"]] = task
    # A complete topological ordering proves dependencies exist and are acyclic.
    waiting = {k: set(t["depends"]) for k, t in tasks.items()}
    while waiting:
        ready = {k for k, dep in waiting.items() if not dep}
        _require(ready, "invalid_dependencies", "任务存在未定义的依赖或循环依赖。")
        waiting = {k: dep - ready for k, dep in waiting.items() if k not in ready}
    ids = set()
    for ev in board["events"]:
        _require(isinstance(ev, dict) and _name(ev.get("id")) and ev["id"] not in ids
                 and ev.get("task") in tasks, "invalid_history", "历史事件缺少任务或编号重复。")
        ids.add(ev["id"])
    return tasks


def initialize(board, root=None):
    """Create exactly once. A repeated call returns the existing board unmodified."""
    base = _root(root)
    with _lock(base, create=True) as p:
        if p.exists():
            current = _read(base, p)
            _validate(current)
            return current
        initial = deepcopy(board)
        _validate(initial)
        _save(base, p, initial, first=True)
        return initial


def load_board(root=None):
    base = _root(root)
    with _lock(base) as path:
        data = _read(base, path)
        _validate(data)
        return data


def load_source(source_id, root=None):
    """Fetch one declared turn. The identifier is never interpreted as a path."""
    base = _root(root)
    _require(_source_id(source_id), "invalid_source", "请使用不含路径的来源编号，如 G01、C01、DOC01 或 A-01。")
    all_sources = _read(base, base / "任务" / "dialogues.json")
    _require(isinstance(all_sources, dict) and isinstance(all_sources.get(source_id), dict),
             "missing_source", "未找到这轮原文。", 404)
    return all_sources[source_id]


def load_event_file(path, root=None):
    base = _root(root)
    candidate = Path(path)
    if not candidate.is_absolute():
        _require(not candidate.drive and not candidate.root, "unsafe_path",
                 "请使用项目内的相对路径或完整绝对路径。", 403)
        candidate = base / candidate
    _require(candidate.suffix.lower() == ".json", "invalid_file", "事件文件须为 .json。")
    return _event(_read(base, candidate, 131072))


def apply_event(payload, root=None):
    """Compare-and-swap one event, then return the entire committed board."""
    event = _event(payload)
    base = _root(root)
    with _lock(base) as path:
        data = _read(base, path)
        tasks = _validate(data)
        _require(event["project_id"] == data.get("project_id"), "wrong_project",
                 "交接单来自其他项目。请先核对项目编号。",409)
        for prev in data["events"]:
            if prev["id"] == event["id"]:
                _require(all(prev.get(k,data["project_id"] if k=="project_id" else None) == event[k] for k in _FIELDS), "id_conflict",
                         "此幂等键已用于不同的请求。请先核对原事件。", 409)
                return data
        _require(data["rev"] == event["rev"], "stale_rev",
                 f"版本已更新至 {data['rev']}，请刷新并核对后再提交。", 409)
        task = tasks.get(event["task"])
        _require(task is not None, "missing_task", "没有这个任务。", 404)
        action, actor = event["action"], event["actor"]
        if event["sources"]:
            ref = _read(base, base / "任务" / "dialogues.json")
            _require(isinstance(ref, dict) and all(isinstance(ref.get(k), dict) for k in event["sources"]),
                     "missing_source", "来源编号在当前项目的原始材料中不存在。")
        if action != "note":
            if action in ("approve", "reopen"):
                _require(actor in ("Codex", "作者"), "review_only",
                         "仅作者或 Codex 可通过或退回任务。", 403)
            else:
                _require(actor == task["owner"], "owner_only", "仅任务负责人可执行此操作。", 403)
            allowed, dest = _TRANSITIONS[action]
            _require(task["status"] in allowed, "invalid_transition",
                     f"当前状态 {task['status']} 不能执行 {action}。", 409)
            if action in ("start", "submit", "approve"):
                missing = [d for d in task["depends"] if tasks[d]["status"] != "done"]
                _require(not missing, "pending_dependencies",
                         "请先完成依赖任务 " + "、".join(missing), 409)
            task["status"] = dest
            if action=="reopen":
                # Any later verdict based on this work must be checked again.
                affected={task["id"]}
                while True:
                    more={k for k,v in tasks.items() if set(v["depends"]) & affected}-affected
                    if not more:break
                    affected.update(more)
                reset=[]
                for k,other in tasks.items():
                    if k!=task["id"] and k in affected and other["status"]!="todo":
                        other["status"]="todo";reset.append(k)
                if reset:event["reopened_dependents"]=reset
        data["rev"] += 1
        event["applied_rev"] = data["rev"]
        event["at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        data["events"].append(event)
        _save(base, path, data)
        return data
