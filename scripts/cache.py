"""Cache helpers for the adversary plan refiner.

The cache reduces token cost by recording which prompts have already been
answered. Each record stores a stable cache key plus an input digest. If both
match, the invoking agent can reuse the previous output instead of calling an
LLM again.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _canonical_json(obj: Any) -> str:
    """Return a deterministic JSON representation for hashing."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def robust_json_loads(text: str) -> Any:
    """Resiliently parse JSON from string, removing potential markdown wrapper fences."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(cleaned[start:end+1])
            except json.JSONDecodeError:
                pass
        raise



def make_cache_key(
    ask: str,
    constraints: list[str] | None = None,
    context_files: list[str] | None = None,
    prior_history: list[dict[str, Any]] | None = None,
) -> str:
    """Build a stable cache key for the current loop state.

    Covers ask/constraints/context_files/prior_history. It intentionally does
    NOT include ``--max-iterations`` or ``--start-phase``: those affect how long
    the loop runs and where it starts, not what a given prompt's answer should
    be. A cached generator/evaluator/refiner output is therefore reused across
    runs that differ only in budget or start phase.
    """
    payload = {
        "ask": ask,
        "constraints": constraints or [],
        "context_files": sorted(context_files or []),
        "prior_history": prior_history or [],
    }
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


def make_input_digest(role: str, prompt: str, context: dict[str, Any] | None = None) -> str:
    """Build a digest for a single prompt/role pair."""
    payload = {"role": role, "prompt": prompt, "context": context or {}}
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


def read_cache(cache_path: Path) -> list[dict[str, Any]]:
    """Read all cache entries from a JSONL file."""
    if not cache_path.exists():
        return []
    entries = []
    with cache_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                # Skip corrupted lines
                continue
    return entries


def find_cached_output(
    cache_path: Path,
    cache_key: str,
    input_digest: str,
) -> dict[str, Any] | None:
    """Return a matching cache entry if one exists.

    Reads both the current ``output_dir`` field and the legacy
    ``output_file`` field (whose value was a directory, despite the name).
    """
    for entry in read_cache(cache_path):
        if entry.get("cache_key") == cache_key and entry.get("input_digest") == input_digest:
            return entry
    return None


def cached_output_dir(entry: dict[str, Any]) -> Path | None:
    """Resolve the output directory from a cache entry, handling legacy fields."""
    value = entry.get("output_dir") or entry.get("output_file")
    if not value:
        return None
    return Path(value)


def append_cache(
    cache_path: Path,
    cache_key: str,
    iteration: int,
    role: str,
    input_digest: str,
    output_dir: Path,
) -> None:
    """Append a new cache entry.

    ``output_dir`` is the directory where the role's output files live, so a
    later cache hit can verify those files still exist before reusing them.
    """
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "cache_key": cache_key,
        "iteration": iteration,
        "role": role,
        "input_digest": input_digest,
        "output_dir": str(output_dir.resolve()),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    with cache_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, separators=(",", ":"), ensure_ascii=True) + "\n")


def load_context_files(context_files: list[str]) -> dict[str, str]:
    """Load optional context files into a filename->content mapping."""
    result: dict[str, str] = {}
    for path_str in context_files or []:
        p = Path(path_str)
        if p.is_file():
            result[p.name] = p.read_text(encoding="utf-8")
        elif p.exists():
            print(f"Warning: Context path '{path_str}' is not a file. Skipping.")
        else:
            print(f"Warning: Context file '{path_str}' not found. Skipping.")
    return result


def get_output_dir(base_dir: Path, iteration: int, role: str) -> Path:
    """Return a deterministic output directory for a given iteration and role."""
    d = base_dir / f"iteration-{iteration}" / role
    d.mkdir(parents=True, exist_ok=True)
    return d
