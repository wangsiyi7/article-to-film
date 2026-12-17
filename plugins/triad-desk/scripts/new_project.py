"""Initialize one independent Windows project with no external dependencies.

Usage: python -B new_project.py --root D:/projects/demo --title 演示 --brief 目标
Source files are read only when explicitly named. Their content is inert data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from pathlib import Path

import os as _os
sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
import task_core as core

# Each parallel review has a separate owner and must be accepted before merging.
_TEMPLATES = {
    "review": (
        "资料审阅与交付",
        (
            ("01", "核对任务与来源", "Codex", (),
             "核对用户目标和资料编号。注明缺失或矛盾处，区分原话与解释。"),
            ("02", "独立提炼要点", "Gemini", ("01",),
             "依据来源逐项说明关键诉求、限制和容易被忽略的原意，标注出处。"),
            ("03", "核查证据与风险", "Antigravity", ("01",),
             "独立核查依据，寻找会改变结论的反例、差异和依赖。列出可验证的检查方式。"),
            ("04", "汇总并交付", "Codex", ("02", "03"),
             "对照两份审阅记录与原始资料，说明采纳和保留的分歧，按用户目标完成交付并复核。"),
        ),
    ),
    "video": (
        "视频内容编排与制作",
        (
            ("01", "核对目标与原始材料", "Codex", (),
             "标清作者、来源和素材使用范围。整理叙述视角、目标观众、播放场景和交付要求。"),
            ("02", "独立梳理叙事", "Gemini", ("01",),
             "提炼核心问题、转折和原句，给出有出处的段落建议，明确哪些内容属于改编。"),
            ("03", "核实来源与制作条件", "Antigravity", ("01",),
             "独立核对引文和依据，识别会改变原意的省略，盘点制作资源、限制和试验方案。"),
            ("04", "编写脚本与分镜", "Codex", ("02", "03"),
             "把确认的内容落到时间轴上，逐段记录叙事动作、画面、声音、来源和切换原因。"),
            ("05", "复核画面与文字", "Gemini", ("04",),
             "检查画面能否传达原意，标明需修改的镜头、视觉参考和素材出处。"),
            ("06", "复核可执行性", "Antigravity", ("04",),
             "核查分镜与原文对应关系、素材缺口、时长、声音和交付规格，列出风险与修正建议。"),
            ("07", "整合并验证交付", "Codex", ("05", "06"),
             "仅执行本次委托范围内的制作。核对文意和来源，若需成片，检查播放、音画、字幕和工程。"),
        ),
    ),
}


def _require(ok, code, message, status=400):
    if not ok:
        raise core.BoardError(code, message, status)


def _text(value, label):
    _require(isinstance(value, str) and value.strip() and "\x00" not in value,
             "invalid_text", f"{label}不能为空或包含空字符。")
    return value


def _source(index, path):
    file = core._safe(Path(path))
    _require(file.suffix.lower() in {".txt", ".md", ".json"},
             "source_format", "仅接受明确指定的 TXT、MD 或 JSON 文件。")
    _require(file.is_file() and file.stat().st_nlink == 1,
             "source_missing", f"请确认 {file.name} 是存在的普通文件且不是链接。")
    raw = file.read_bytes()
    try:
        text = _text(raw.decode("utf-8-sig"), file.name)
        if file.suffix.lower() == ".json":
            # Validate syntax, then retain the exact text, including layout.
            json.loads(text, parse_constant=core._bad_number)
    except core.BoardError:
        raise
    except (ValueError, RecursionError) as exc:
        raise core.BoardError("invalid_source", f"请检查 {file.name} 的 UTF-8 编码或 JSON 语法。") from exc
    return {"id": f"SRC{index:02d}", "title": file.stem, "prompt": text, "answer": "",
            "source": file.name, "platform": "原始资料",
            "sha256": hashlib.sha256(raw).hexdigest()}


def _ensure_unused(base):
    folder = core._safe(base / "任务", base)
    _require(not folder.exists() or folder.is_dir(), "invalid_folder", "任务路径被文件占用。", 409)
    for name in ("board.json", "dialogues.json"):
        _require(not core._safe(folder / name, base).exists(), "project_exists",
                 "目标目录中已有任务或原文，未覆盖。可直接打开原项目或指定另一目录。", 409)
    lock = core._safe(folder / ".board.lock", base)
    _require(not lock.exists() or (lock.is_file() and lock.stat().st_nlink == 1),
             "unsafe_path", "任务锁文件路径异常，请核对项目目录。", 403)
    return folder


def create_project(root, title, brief, template="review", sources=()):
    """Create a board and source snapshots once. Never inherit the current board."""
    base = core._safe(Path(root))
    _require(base != base.parent and base.parent.is_dir() and
             (not base.exists() or base.is_dir()), "invalid_root",
             "项目须为本地 D 盘目录，且上级目录已存在。")
    _ensure_unused(base)
    title, brief = _text(title, "项目名").strip(), _text(brief, "目标")
    _require(template in _TEMPLATES, "unknown_template", "可选模板为 review 或 video。")
    docs = {"BRIEF": {"id": "BRIEF", "title": "项目委托", "prompt": brief, "answer": "",
                      "platform": "用户", "source": "用户输入"}}
    for i, path in enumerate(sources, 1):
        doc = _source(i, path)
        docs[doc["id"]] = doc
    stage, steps = _TEMPLATES[template]
    board = {
        "project_id": "TRIAD-" + uuid.uuid4().hex[:16].upper(),
        "title": title, "brief": brief, "template": template, "stage": stage,
        "rev": 0, "events": [],
        "tasks": [{"id": k, "title": t, "owner": owner, "status": "todo",
                   "description": desc, "depends": list(deps), "sources": list(docs)}
                  for k, t, owner, deps, desc in steps],
    }
    core._validate(board)
    if not base.exists():
        core._safe(base).mkdir(exist_ok=True)
    # All readers can treat the board's presence as the commit point.
    folder = _ensure_unused(base)
    with core._lock(base, create=True) as board_path:
        _ensure_unused(base)
        manifest = core._safe(folder / "dialogues.json", base)
        core._save(base, manifest, docs, first=True)
        try:
            core._save(base, board_path, board, first=True)
        except BaseException:
            # If the commit fails, remove only the just-created, unchanged file.
            if (not core._safe(board_path, base).exists() and
                    core._read(base, manifest) == docs):
                core._safe(manifest, base).unlink()
            raise
    return board


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="为独立项目创建三端协作任务，保留已有资料。")
    parser.add_argument("--root", required=True, help="项目根目录的 D 盘绝对路径")
    parser.add_argument("--title", required=True, help="项目名称")
    parser.add_argument("--brief", required=True, help="用户目标，作为 BRIEF 原文保存")
    parser.add_argument("--template", choices=tuple(_TEMPLATES), default="review",
                        help="review 通用审阅，video 视频编排与制作")
    parser.add_argument("--source", action="append", default=[], metavar="FILE",
                        help="D 盘 UTF-8 文本、Markdown 或 JSON 绝对路径，一次指定一个，可重复")
    args = parser.parse_args(argv)
    try:
        board = create_project(args.root, args.title, args.brief, args.template, args.source)
        out = {k: board[k] for k in ("project_id", "title", "template")}
        out.update(root=str(Path(args.root)), task_count=len(board["tasks"]),
                   source_count=len(board["tasks"][0]["sources"]))
        print(json.dumps(out, ensure_ascii=False))
        return 0
    except core.BoardError as exc:
        info, code = exc.as_dict(), 2
    except (OSError, UnicodeError, ValueError) as exc:
        info = {"code": "storage_error", "status": 500, "message": "项目初始化失败，请检查路径或文件权限。",
                "errno": getattr(exc, "errno", None)}
        code = 1
    print(json.dumps(info, ensure_ascii=False), file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
