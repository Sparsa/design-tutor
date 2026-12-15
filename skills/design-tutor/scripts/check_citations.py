#!/usr/bin/env python3
"""Check `path:line` [anchor] citations in markdown files against source trees.

Usage:
    check_citations.py [--config .design-tutor.toml] [--root DIR ...] [options] FILE.md ...

A citation is a backticked location, normally followed by an anchor in
square brackets:

    `dcache.sv:66` [DRAIN_WRITE]
    `rtl:store_buffer.sv:27` [head_q]
    `dcache.sv:97` [reservation_valid_q]
    `dcache.sv:10` [comment: Reservation model]

The anchor is required unless --allow-bare is given. It must be a code token
of at least three characters, matched as a whole word outside comments. A
match that exists only in a comment is reported separately and fails; use
`[comment: text]` to cite a comment deliberately.

The file must exist, the line numbers must be valid, the cited range must be
no wider than --max-span, and the anchor must occur on the cited lines (plus
--slack lines, default 0).

Paths resolve relative to a configured source root, with an optional
`<source>:` prefix. A path that does not resolve under a source root is also
tried relative to the config file's folder (the repository root) and accepted
only if it lands inside a source root. Bare file names are searched in each
source's `search` directories. Absolute paths and paths that escape every
source root are rejected.

Exit status:
    0  every citation holds
    1  at least one citation is broken (or --strict and a warning exists)
    2  usage or configuration error (missing/invalid config, missing path,
       no TOML reader, missing markdown file)

Requires Python 3.9+ with the `tomli` package for --config, or Python 3.11+
(which has `tomllib`). Without a config, --root works on any supported Python.
"""
from __future__ import annotations

import argparse
import fnmatch
import os
import re
import sys
from pathlib import Path

DEFAULT_EXCLUDE = (".git", "sim_build", "work", "build", "__pycache__")
MAX_FILE_BYTES = 8 * 1024 * 1024

SV_EXTS = {".sv", ".svh", ".v", ".vh", ".vs"}
C_EXTS = {".c", ".h", ".cc", ".cpp", ".cxx", ".hh", ".hpp"}
ASM_EXTS = {".s"}  # covers .s and .S (suffix is lowercased)
FILELIST_EXTS = {".f", ".fl", ".filelist"}
PY_EXTS = {".py"}
HASH_EXTS = {".toml", ".sh", ".bash", ".zsh", ".mk", ".tcl", ".yaml", ".yml"}
VHDL_EXTS = {".vhd", ".vhdl"}
MAKEFILE_NAMES = {"Makefile", "GNUmakefile", "makefile"}
HASH_EXTS_NAMES = MAKEFILE_NAMES | {"Dockerfile", "Containerfile", "Rakefile"}
KNOWN_EXTENSIONLESS = MAKEFILE_NAMES | {
    "Dockerfile", "Containerfile", "Rakefile", "Jenkinsfile", "Vagrantfile", "BUILD", "WORKSPACE"
}

LINE_SPEC_RE = re.compile(r"^\s*[Ll]?\d+(?:\s*[-,]\s*[Ll]?\d+)*\s*$")

LOC_RE = re.compile(
    r"^(?:(?P<prefix>[A-Za-z0-9_.-]+):)?"
    r"(?P<path>[^:\s]+)"
    r":\s*(?P<lines>[Ll]?\d+(?:\s*[-,]\s*[Ll]?\d+)*(?:\s*:\s*\d+)?)$"
)

LOOSE_RE = re.compile(
    r"(?<![\w/.-])"
    r"(?P<loc>(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+)"
    r"(?::\s*|#L?)"
    r"(?P<lines>\d+(?:\s*[-,:\u2013\u2014]\s*\d+)*)"
)

FENCE_RE = re.compile(r"^\s*(```|~~~)")


class ConfigError(Exception):
    """A problem with the configuration or command line, not a citation."""


class Source:
    def __init__(self, name: str, root: Path, search: list[Path], exclude: list[str]):
        self.name = name
        self.root = root
        self.search = search
        self.exclude = exclude
        self._index: dict[str, list[Path]] | None = None

    def _excluded_name(self, name: str) -> bool:
        return any(fnmatch.fnmatch(name, pat) for pat in self.exclude)

    def is_excluded(self, path: Path) -> bool:
        try:
            rel = path.relative_to(self.root)
        except ValueError:
            return True
        return any(self._excluded_name(part) for part in rel.parts)

    def index(self) -> dict[str, list[Path]]:
        if self._index is None:
            idx: dict[str, list[Path]] = {}
            for d in self.search:
                if not d.is_dir():
                    continue
                for dirpath, dirnames, filenames in os.walk(d, followlinks=False):
                    dirnames[:] = sorted(
                        x for x in dirnames
                        if not x.startswith(".") and not self._excluded_name(x)
                    )
                    for fn in filenames:
                        p = Path(dirpath) / fn
                        if self.is_excluded(p):
                            continue
                        idx.setdefault(fn, []).append(p.resolve())
            self._index = idx
        return self._index


def load_config(path: Path) -> dict:
    try:
        import tomllib  # Python 3.11+
    except ModuleNotFoundError:
        try:
            import tomli as tomllib  # type: ignore
        except ModuleNotFoundError:
            raise ConfigError(
                "need Python 3.11+ (tomllib) or the tomli package to read --config; "
                "or pass --root instead of --config"
            )
    try:
        with open(path, "rb") as f:
            return tomllib.load(f)
    except FileNotFoundError:
        raise ConfigError("config file not found: %s" % path)
    except IsADirectoryError:
        raise ConfigError("config path is a directory: %s" % path)
    except OSError as e:
        raise ConfigError("cannot read config %s: %s" % (path, e))
    except tomllib.TOMLDecodeError as e:  # type: ignore[attr-defined]
        raise ConfigError("invalid TOML in %s: %s" % (path, e))


def build_sources(cfg: dict, base: Path) -> list[Source]:
    raw = cfg.get("sources", [])
    if not isinstance(raw, list):
        raise ConfigError("'sources' must be an array of tables")
    if not raw:
        raise ConfigError("config has no [[sources]]")
    sources: list[Source] = []
    for i, s in enumerate(raw):
        if not isinstance(s, dict):
            raise ConfigError("sources[%d] must be a table" % i)
        if "path" not in s:
            raise ConfigError("sources[%d] is missing 'path'" % i)
        path = s["path"]
        if not isinstance(path, str) or not path:
            raise ConfigError("sources[%d].path must be a non-empty string" % i)
        root = Path(os.path.expanduser(path))
        root = root.resolve() if root.is_absolute() else (base / root).resolve()
        search = s.get("search", ["."])
        if not isinstance(search, list) or not all(isinstance(x, str) for x in search):
            raise ConfigError("sources[%d].search must be an array of strings" % i)
        exclude = s.get("exclude", list(DEFAULT_EXCLUDE))
        if not isinstance(exclude, list) or not all(isinstance(x, str) for x in exclude):
            raise ConfigError("sources[%d].exclude must be an array of strings" % i)
        name = s.get("name", "")
        if not isinstance(name, str):
            raise ConfigError("sources[%d].name must be a string" % i)
        search_paths = []
        for d in search:
            dp = Path(os.path.expanduser(d))
            dp = dp.resolve() if dp.is_absolute() else (root / dp).resolve()
            search_paths.append(dp)
        sources.append(Source(name, root, search_paths, exclude))
    return sources


def make_root_source(path_text: str) -> Source:
    root = Path(os.path.expanduser(path_text))
    root = root.resolve() if root.is_absolute() else (Path.cwd() / root).resolve()
    return Source("", root, [root], list(DEFAULT_EXCLUDE))


def _comment_style(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in SV_EXTS or suffix in C_EXTS:
        return "c"
    if suffix in ASM_EXTS:
        return "asm"
    if suffix in FILELIST_EXTS:
        return "filelist"
    if suffix in PY_EXTS or suffix in HASH_EXTS:
        return "hash"
    if path.name in HASH_EXTS_NAMES or path.name.startswith("Makefile."):
        return "hash"
    if suffix in VHDL_EXTS:
        return "dash"
    return "none"


def split_comments(lines: list[str], path: Path) -> tuple[list[str], list[str]]:
    """Return (code-only lines, comment-only lines), preserving line count."""
    style = _comment_style(path)
    code_out: list[str] = []
    comment_out: list[str] = []
    in_block = False
    for line in lines:
        code_chars: list[str] = []
        comment_chars: list[str] = []
        i = 0
        n = len(line)
        while i < n:
            if in_block:
                end = line.find("*/", i)
                if end < 0:
                    comment_chars.append(line[i:])
                    i = n
                else:
                    comment_chars.append(line[i:end + 2])
                    i = end + 2
                    in_block = False
                continue
            if style in ("c", "filelist", "asm") and line.startswith("//", i):
                comment_chars.append(line[i:])
                i = n
                continue
            if style in ("c", "filelist", "asm") and line.startswith("/*", i):
                comment_chars.append("/*")
                i += 2
                in_block = True
                continue
            if style in ("hash", "filelist", "asm") and line[i] == "#":
                comment_chars.append(line[i:])
                i = n
                continue
            if style == "dash" and line.startswith("--", i):
                comment_chars.append(line[i:])
                i = n
                continue
            code_chars.append(line[i])
            i += 1
        code_out.append("".join(code_chars))
        comment_out.append("".join(comment_chars))
    return code_out, comment_out


def _drop_column(norm: str) -> str:
    """Drop a trailing ':column' when it follows a line or range."""
    head, sep, last = norm.rpartition(":")
    if not sep or not last.isdigit() or not head:
        return norm
    before, sep2, previous = head.rpartition(":")
    if sep2 and LINE_SPEC_RE.match(previous):
        return head
    return norm


def _looks_like_file(path_text: str) -> bool:
    """A citation path needs a file extension or a known extensionless name."""
    base = path_text.replace("\\", "/").rsplit("/", 1)[-1]
    if base in KNOWN_EXTENSIONLESS:
        return True
    if "." not in base:
        return False
    ext = base.rsplit(".", 1)[1]
    return bool(ext) and not ext.isdigit()


def parse_location(text: str) -> dict | None:
    """Parse a backticked location, tolerating 'see file:12' spans."""
    text = text.strip()
    candidates = [text]
    parts = text.split()
    if len(parts) > 1:
        candidates.append(parts[-1])
    for candidate in candidates:
        if not candidate:
            continue
        norm = candidate.replace("#L", ":").replace("\u2013", "-").replace("\u2014", "-")
        norm = _drop_column(norm)
        m = LOC_RE.match(norm)
        if m:
            prefix = m.group("prefix")
            path = m.group("path")
            if not _looks_like_file(path):
                continue
            loc = (prefix + ":" + path) if prefix else path
            return {"loc": loc, "lines": m.group("lines")}
    return None


def find_anchor(line: str, pos: int) -> tuple[str | None, int]:
    """Find the balanced [...] anchor after a citation, if there is one."""
    while pos < len(line) and line[pos] in " \t*|":
        pos += 1
    if pos >= len(line) or line[pos] != "[":
        return None, pos
    depth = 0
    for i in range(pos, len(line)):
        if line[i] == "[":
            depth += 1
        elif line[i] == "]":
            depth -= 1
            if depth == 0:
                return line[pos + 1:i], i + 1
    return None, pos


def find_citations(line: str) -> tuple[list[tuple[dict, str | None, int, int]], list[tuple[int, int]]]:
    found: list[tuple[dict, str | None, int, int]] = []
    spans: list[tuple[int, int]] = []
    for m in re.finditer(r"`([^`\n]+)`", line):
        parsed = parse_location(m.group(1))
        if parsed is None:
            continue
        anchor, _ = find_anchor(line, m.end())
        found.append((parsed, anchor, m.start(), m.end()))
        spans.append((m.start(), m.end()))
    return found, spans


def strip_column(spec: str) -> str:
    if ":" in spec:
        base, _, col = spec.rpartition(":")
        if col.strip().isdigit() and base.strip():
            return base
    return spec


def _strip_l(tok: str) -> str:
    tok = tok.strip()
    return tok[1:].strip() if tok[:1] in ("L", "l") else tok


def parse_ranges(spec: str, max_span: int, max_ranges: int) -> list[tuple[int, int]]:
    spec = strip_column(spec).strip()
    ranges: list[tuple[int, int]] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            raise ValueError("empty line range")
        if "-" in part:
            a, _, b = part.partition("-")
            a, b = _strip_l(a), _strip_l(b)
            if not a.isdigit() or not b.isdigit():
                raise ValueError("bad line range %r" % part)
            lo, hi = int(a), int(b)
            if hi < lo:
                raise ValueError("reversed line range %s" % part)
        else:
            single = _strip_l(part)
            if not single.isdigit():
                raise ValueError("bad line number %r" % part)
            lo = hi = int(single)
        if lo < 1:
            raise ValueError("line numbers start at 1")
        if hi - lo + 1 > max_span:
            raise ValueError("range %s is wider than --max-span %d" % (part, max_span))
        ranges.append((lo, hi))
    if len(ranges) > max_ranges:
        raise ValueError("more than --max-ranges %d ranges" % max_ranges)
    return ranges


def _word_pattern(text: str) -> re.Pattern:
    return re.compile(r"(?<![A-Za-z0-9_])" + re.escape(text) + r"(?![A-Za-z0-9_])")


def _nearest(anchor: str, lines: list[str], ranges: list[tuple[int, int]]) -> list[int]:
    pat = _word_pattern(anchor)
    hits = [i + 1 for i, line in enumerate(lines) if pat.search(line)]
    if not hits:
        return []

    def distance(ln: int) -> int:
        return min(0 if lo <= ln <= hi else min(abs(ln - lo), abs(ln - hi)) for lo, hi in ranges)

    hits.sort(key=lambda ln: (distance(ln), ln))
    return hits[:3]


def _normalize_anchor(anchor: str) -> tuple[str, bool, bool]:
    text = anchor.strip()
    backticked = len(text) >= 2 and text.startswith("`") and text.endswith("`")
    if backticked:
        text = text[1:-1].strip()
    if text.lower().startswith("comment:"):
        return text[len("comment:"):].strip(), True, True
    return text, False, backticked


class Resolver:
    def __init__(self, sources: list[Source], config_dir: Path | None = None):
        self.sources = sources
        self.config_dir = config_dir
        self._cache: dict[Path, tuple[list[str], list[str]]] = {}

    def read_lines(self, path: Path) -> tuple[list[str], list[str]]:
        if path not in self._cache:
            try:
                size = path.stat().st_size
            except OSError as e:
                raise ValueError("cannot read source file: %s" % e)
            if size > MAX_FILE_BYTES:
                raise ValueError("source file is larger than %d bytes" % MAX_FILE_BYTES)
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError as e:
                raise ValueError("cannot read source file: %s" % e)
            lines = text.splitlines()
            code, comments = split_comments(lines, path)
            self._cache[path] = (code, comments)
        return self._cache[path]

    def _ambiguous(self, hits: list[Path], candidates: list[Source]) -> str:
        roots = [s.root for s in candidates]
        rels: list[Path] = []
        for h in hits:
            for r in roots:
                if h.is_relative_to(r):
                    rels.append(h.relative_to(r))
                    break
        suffixes = _shortest_unique_suffix(rels)
        if len(set(suffixes)) < len(suffixes) and candidates and candidates[0].name and rels:
            example = "`%s:%s`" % (candidates[0].name, rels[0])
        else:
            example = ", ".join("`%s`" % x for x in suffixes[:2])
        return (
            "ambiguous file name (%d matches: %s); cite a source prefix or a unique path suffix, e.g. %s"
            % (len(hits), ", ".join(str(h) for h in hits[:4]), example)
        )

    def resolve(self, loc: str) -> tuple[Path | None, str]:
        prefix, sep, rest = loc.partition(":")
        named = [s for s in self.sources if s.name and s.name == prefix and rest]
        if named:
            candidates = named
            loc = rest
        else:
            candidates = self.sources

        p = Path(os.path.expanduser(loc))
        if p.is_absolute():
            return None, "absolute paths are not allowed; cite a path under a source root"

        if "/" in loc or "\\" in loc:
            hits: list[Path] = []
            excluded: list[Path] = []
            for s in candidates:
                q = (s.root / p).resolve()
                if not q.is_file():
                    continue
                if not q.is_relative_to(s.root):
                    continue
                if s.is_excluded(q):
                    excluded.append(q)
                    continue
                hits.append(q)
            if not hits and self.config_dir is not None:
                # A path may be written relative to the repository (the config
                # file's folder) rather than to a source root; accept it only
                # if it still lands inside a source root.
                for s in candidates:
                    q = (self.config_dir / p).resolve()
                    if not q.is_file():
                        continue
                    if not q.is_relative_to(s.root):
                        continue
                    if s.is_excluded(q):
                        excluded.append(q)
                        continue
                    hits.append(q)
            hits = sorted(set(hits))
            if len(hits) == 1:
                return hits[0], ""
            if len(hits) > 1:
                return None, self._ambiguous(hits, candidates)
            if excluded:
                return None, "path is excluded by the source's exclude list: %s" % excluded[0]
            if ".." in p.parts:
                return None, "outside every source root"
            return None, "file not found"

        hits = []
        for s in candidates:
            for h in s.index().get(loc, []):
                if h.is_relative_to(s.root) and not s.is_excluded(h):
                    hits.append(h)
        hits = sorted(set(hits))
        if len(hits) == 1:
            return hits[0], ""
        if len(hits) > 1:
            return None, self._ambiguous(hits, candidates)
        return None, "file not found"


def _shortest_unique_suffix(rels: list[Path]) -> list[str]:
    if not rels:
        return []
    max_parts = max(len(r.parts) for r in rels)
    for n in range(1, max_parts + 1):
        suffixes = ["/".join(r.parts[-n:]) for r in rels]
        if len(set(suffixes)) == len(suffixes):
            return suffixes
    return [str(r) for r in rels]


def _check_citation(
    md: Path,
    lineno: int,
    parsed: dict,
    anchor: str | None,
    resolver: Resolver,
    a: argparse.Namespace,
) -> str | None:
    where = "%s:%d: `%s:%s`%s" % (
        md,
        lineno,
        parsed["loc"],
        parsed["lines"],
        " [%s]" % anchor if anchor else "",
    )
    path, why = resolver.resolve(parsed["loc"])
    if path is None:
        return "%s -> %s" % (where, why)
    try:
        code_lines, comment_lines = resolver.read_lines(path)
    except ValueError as e:
        return "%s -> %s" % (where, e)
    try:
        ranges = parse_ranges(parsed["lines"], a.max_span, a.max_ranges)
    except ValueError as e:
        return "%s -> %s" % (where, e)
    for lo, hi in ranges:
        if lo < 1 or hi > len(code_lines):
            return "%s -> line %d-%d beyond end of file (%d lines)" % (
                where, lo, hi, len(code_lines)
            )
    if anchor is None:
        if a.allow_bare:
            return None
        return "%s -> missing anchor (add [identifier], or pass --allow-bare)" % where

    text, is_comment, allow_short = _normalize_anchor(anchor)
    if not text:
        return "%s -> empty anchor" % where
    if not is_comment and not allow_short and len(text) < 3:
        return "%s -> anchor %r is shorter than 3 characters (put a short code fragment in backticks)" % (
            where, text
        )

    if is_comment:
        haystack = "\n".join(
            "\n".join(comment_lines[max(0, lo - 1 - a.slack):min(len(comment_lines), hi + a.slack)])
            for lo, hi in ranges
        )
        if text in haystack:
            return None
        return "%s -> comment text not found on the cited lines" % where

    pat = _word_pattern(text)
    for lo, hi in ranges:
        for i in range(max(0, lo - 1 - a.slack), min(len(code_lines), hi + a.slack)):
            if pat.search(code_lines[i]):
                return None
    for lo, hi in ranges:
        for i in range(max(0, lo - 1 - a.slack), min(len(comment_lines), hi + a.slack)):
            if text in comment_lines[i]:
                return "%s -> anchor only in a comment (cite the logic, or use [comment: %s])" % (
                    where, text
                )
    near = _nearest(text, code_lines, ranges)
    hint = " (found at line %s)" % ", ".join(map(str, near)) if near else " (not in file)"
    return "%s -> anchor not on cited lines%s" % (where, hint)


def _iter_lines(text: str):
    in_fence = False
    fence = ""
    for lineno, line in enumerate(text.splitlines(), 1):
        m = FENCE_RE.match(line)
        if m:
            marker = m.group(1)
            if not in_fence:
                in_fence = True
                fence = marker
            elif marker == fence:
                in_fence = False
                fence = ""
            yield lineno, line, True
            continue
        yield lineno, line, in_fence


def check_file(md: Path, resolver: Resolver, a: argparse.Namespace) -> tuple[int, list[str], list[str]]:
    try:
        text = md.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        raise ConfigError("cannot read %s: %s" % (md, e))

    n = 0
    errors: list[str] = []
    warnings: list[str] = []
    seen_unparsed: set[tuple[int, str]] = set()

    for lineno, line, in_code in _iter_lines(text):
        if in_code and not a.include_code:
            continue
        citations, spans = find_citations(line)
        for parsed, anchor, _start, _end in citations:
            n += 1
            err = _check_citation(md, lineno, parsed, anchor, resolver, a)
            if err:
                errors.append(err)

        masked = list(line)
        for start, end in spans:
            for i in range(start, min(end, len(masked))):
                masked[i] = " "
        for m in LOOSE_RE.finditer("".join(masked)):
            if not _looks_like_file(m.group("loc")):
                continue
            key = (lineno, m.group(0))
            if key in seen_unparsed:
                continue
            seen_unparsed.add(key)
            warnings.append(
                "%s:%d: citation-like text not in the strict form "
                "(use a backticked `path:line` [anchor]): %s" % (md, lineno, m.group(0))
            )

    if n == 0 and not a.allow_empty:
        errors.append("%s: no citations found (pass --allow-empty to allow this)" % md)
    return n, errors, warnings


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", type=Path, help=".design-tutor.toml")
    ap.add_argument("--root", action="append", default=[], help="source root (repeatable; used without --config)")
    ap.add_argument("--slack", type=int, default=0, help="lines of tolerance around the cited range (default 0, max 10)")
    ap.add_argument("--max-span", type=int, default=40, help="maximum width of one cited range (default 40)")
    ap.add_argument("--max-ranges", type=int, default=5, help="maximum ranges in one citation (default 5)")
    ap.add_argument("--allow-bare", action="store_true", help="allow a location without an anchor")
    ap.add_argument("--allow-empty", action="store_true", help="do not fail a file that has no citations")
    ap.add_argument("--include-code", action="store_true", help="also check citations inside fenced code blocks")
    ap.add_argument("--strict", action="store_true", help="treat warnings as failures (exit 1)")
    ap.add_argument("files", nargs="+", type=Path)
    a = ap.parse_args(argv)

    if a.slack < 0 or a.slack > 10:
        ap.error("--slack must be between 0 and 10")
    if a.max_span < 1:
        ap.error("--max-span must be at least 1")
    if a.max_ranges < 1:
        ap.error("--max-ranges must be at least 1")

    try:
        sources: list[Source] = []
        config_dir: Path | None = None
        if a.config:
            cfg = load_config(a.config)
            config_dir = a.config.resolve().parent
            sources = build_sources(cfg, config_dir)
        for root in a.root:
            sources.append(make_root_source(root))
        if not sources:
            sources = [make_root_source(".")]
    except ConfigError as e:
        print("check_citations: %s" % e, file=sys.stderr)
        return 2

    for s in sources:
        if not s.root.is_dir():
            print("check_citations: warning: source root does not exist: %s" % s.root, file=sys.stderr)

    resolver = Resolver(sources, config_dir)
    total = 0
    all_err: list[str] = []
    all_warn: list[str] = []
    try:
        for f in a.files:
            if not f.is_file():
                print("check_citations: no such file: %s" % f, file=sys.stderr)
                return 2
            n, errs, warns = check_file(f, resolver, a)
            total += n
            all_err += errs
            all_warn += warns
    except ConfigError as e:
        print("check_citations: %s" % e, file=sys.stderr)
        return 2

    for w in all_warn:
        print("WARN " + w)
    for e in all_err:
        print("BROKEN " + e)
    print("check_citations: %d citations, %d broken, %d warnings" % (total, len(all_err), len(all_warn)))
    if all_err:
        return 1
    if a.strict and all_warn:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
