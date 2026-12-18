"""Usage stats (usage.jsonl, append-only) and recent history (history.json, capped)."""
import json, time
from collections import Counter
from datetime import date, timedelta
from . import paths

HISTORY_MAX = 50
TEXT_MAX = 4000


def _usage_path():
    return paths.state_dir() / "usage.jsonl"


def _history_path():
    return paths.state_dir() / "history.json"


def record(entry: dict) -> None:
    now = entry.get("ts") or time.time()
    row = {"ts": now, "label": entry.get("label", ""), "words": len(str(entry.get("input", "")).split()),
           "tokensIn": int(entry.get("tokensIn", 0)), "tokensOut": int(entry.get("tokensOut", 0)),
           "ms": int(entry.get("ms", 0)), "provider": entry.get("provider", ""), "model": entry.get("model", "")}
    paths.ensure(paths.state_dir())
    with open(_usage_path(), "a") as f:
        f.write(json.dumps(row) + "\n")
    hist = history(HISTORY_MAX)
    hist.insert(0, {"ts": now, "label": row["label"], "provider": row["provider"],
                    "input": str(entry.get("input", ""))[:TEXT_MAX], "output": str(entry.get("output", ""))[:TEXT_MAX]})
    paths.write_private(_history_path(), json.dumps(hist[:HISTORY_MAX]))


def _rows():
    try:
        lines = _usage_path().read_text().splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def summary(days: int | None) -> dict:
    now = time.time()
    rows = [r for r in _rows() if days is None or r.get("ts", 0) >= now - days * 86400]
    runs = len(rows)
    span = days or 30
    today = date.today()
    buckets = {(today - timedelta(days=i)).isoformat(): {"runs": 0, "tokens": 0} for i in range(span)}
    for r in rows:
        d = date.fromtimestamp(r.get("ts", 0)).isoformat()
        if d in buckets:
            buckets[d]["runs"] += 1
            buckets[d]["tokens"] += r.get("tokensIn", 0) + r.get("tokensOut", 0)
    top = Counter(r.get("label", "") for r in rows).most_common(5)
    return {
        "runs": runs,
        "words": sum(r.get("words", 0) for r in rows),
        "tokensIn": sum(r.get("tokensIn", 0) for r in rows),
        "tokensOut": sum(r.get("tokensOut", 0) for r in rows),
        "totalMs": sum(r.get("ms", 0) for r in rows),
        "avgMs": round(sum(r.get("ms", 0) for r in rows) / runs) if runs else 0,
        "daily": [{"date": d, **buckets[d]} for d in sorted(buckets)],
        "top": [{"label": l, "count": c} for l, c in top],
    }


def history(limit: int = 20) -> list:
    try:
        data = json.loads(_history_path().read_text())
        return data[:limit] if isinstance(data, list) else []
    except (OSError, ValueError):
        return []
