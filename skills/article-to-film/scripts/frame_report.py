"""Report intervals of accepted rendered frames. No API calls or file writes."""
import json, argparse, statistics, math
from collections import defaultdict
from pathlib import Path
from datetime import datetime

def report(root):
    if not root.is_absolute() or not root.is_dir():
        raise ValueError("Expected an absolute log directory")
    frames, events, devices, shots = {}, defaultdict(int), defaultdict(list), defaultdict(list)
    duplicate = skipped = 0
    for p in sorted(root.glob("frames-*.jsonl")):
        for i, line in enumerate(p.read_text(encoding="utf-8-sig").splitlines(),1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                if row["state"] != "done":
                    skipped += 1
                    continue
                key = row["id"]
                shot, number = key.rsplit("-",1)
                if not shot or not number.isdigit() or str(int(number))!=number:
                    raise ValueError("Invalid frame id")
                a,b = (datetime.fromisoformat(row[k]) for k in ("start","end"))
                if a.utcoffset() is None or b.utcoffset() is None or b<=a:
                    raise ValueError("Invalid timestamp")
                device = row.get("usage",{}).get("device") or "unknown"
                if isinstance(device,list):
                    device = "+".join(device)
                if key in frames:
                    if frames[key] != row:
                        raise ValueError("Conflicting accepted frame "+key)
                    duplicate += 1
                    continue
                frames[key]=row
                events[a]+=1
                events[b]-=1
                devices[device].append((b-a).total_seconds())
                shots[shot].append(int(number))
            except (KeyError,TypeError,ValueError,AttributeError) as e:
                raise ValueError(f"{p.name} line {i}: {e}") from e
    if not frames:
        raise ValueError("No accepted frames")
    depth = 0
    last = min(events)
    bins = defaultdict(float)
    for t,change in sorted(events.items()):
        if t>last:
            bins[depth]+=(t-last).total_seconds()
        depth += change
        last = t
    def summary(seq):
        return dict(frames=len(seq),sum_s=round(sum(seq),3),median_s=round(statistics.median(seq),3),
                    p95_s=round(sorted(seq)[math.ceil(.95*len(seq))-1],3))
    return dict(accepted=len(frames),shots=len(shots),duplicates=duplicate,skipped=skipped,
                internal_gaps={s:max(v)-min(v)+1-len(v) for s,v in shots.items() if max(v)-min(v)+1!=len(v)},
                first=min(events).isoformat(),last=max(events).isoformat(),
                span_s=round((max(events)-min(events)).total_seconds(),3),
                overlap_s={k:round(v,3) for k,v in sorted(bins.items())},
                devices={k:summary(v) for k,v in devices.items()},
                gpu_utilization=None,attributable_cu=None)
if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("logs",type=Path)
    print(json.dumps(report(ap.parse_args().logs),ensure_ascii=False,indent=2))
