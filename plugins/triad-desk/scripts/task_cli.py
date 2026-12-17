"""A local CLI for the same board used by the web and MCP clients."""
from __future__ import annotations

import argparse
import json
import sys
import os as _os
sys.path.insert(0, _os.path.dirname(_os.path.realpath(__file__)))
from task_core import BoardError, apply_event, load_board, load_event_file, load_source


def _dump(obj, file=sys.stdout):
    print(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), file=file)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="读取同一个 D 盘项目中的对话、任务与事件。")
    parser.add_argument("--root", help="项目根绝对路径，优先于 TRIAD_PROJECT_ROOT 和默认根")
    commands = parser.add_subparsers(dest="command", required=True)
    status = commands.add_parser("status", help="显示看板摘要")
    status.add_argument("--json", action="store_true", help="完整 JSON，包含所有事件")
    show = commands.add_parser("show", help="显示一项任务的内容与历史")
    show.add_argument("task")
    source = commands.add_parser("source", help="读取一项来源，如 G01 或 DOC01")
    source.add_argument("source_id")
    event = commands.add_parser("event", help="提交本项目内的一份 JSON 事件")
    event.add_argument("--file", required=True, help="绝对路径或相对项目根目录的路径")
    args = parser.parse_args(argv)
    try:
        if args.command == "event":
            payload = load_event_file(args.file, args.root)
            board = apply_event(payload, args.root)
            _dump({"rev": board["rev"], "event": next(e for e in board["events"]
                                                     if e["id"] == payload["id"])})
        elif args.command == "source":
            _dump(load_source(args.source_id, args.root))
        else:
            board = load_board(args.root)
            if args.command == "show":
                task = next((t for t in board["tasks"] if t["id"] == args.task), None)
                if task is None:
                    raise BoardError("missing_task", "没有这个任务。", 404)
                _dump({"rev": board["rev"], "task": task,
                       "events": [e for e in board["events"] if e["task"] == args.task or args.task in e.get("reopened_dependents",[])]})
            elif args.json:
                _dump(board)
            else:
                print(f"{board.get('project_id','')} · {board['title']} · {board['stage']} · v{board['rev']}")
                print(board["brief"])
                for item in board["tasks"]:
                    print(f"{item['id']}\t{item['status']}\t{item['owner']}\t{item['title']}")
        return 0
    except BoardError as e:
        _dump(e.as_dict(), file=sys.stderr)
        return 2
    except OSError as e:
        _dump({"code": "storage_error", "message": "无法读写项目文件。",
               "status": 500, "errno": e.errno}, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
