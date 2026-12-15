"""Unit tests for check_citations.py against the self-contained eval fixture.

Run from this directory:

    python3 -m pytest test_check_citations.py
"""
from __future__ import annotations

import builtins
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_citations as cc  # noqa: E402

FIXTURE = HERE.parent / "evals" / "files"
CONFIG = FIXTURE / ".design-tutor.toml"
DCACHE = FIXTURE / "rtl" / "dcache.sv"
STORE = FIXTURE / "rtl" / "store_buffer.sv"


def line_of(path: Path, needle: str, start: int = 1) -> int:
    for i, line in enumerate(path.read_text().splitlines(), 1):
        if i >= start and needle in line:
            return i
    raise AssertionError("%r not found in %s" % (needle, path))


DW = line_of(DCACHE, "    DRAIN_WRITE,", 60)
DP = line_of(DCACHE, "    DRAIN_POP", 60)
RV = line_of(DCACHE, "logic [NUM_HARTS-1:0]   reservation_valid_q;")
RA = line_of(DCACHE, "reservation_addr_q[sc_hart_i]")
POP = line_of(DCACHE, "assign sb_pop")
HEAD = line_of(STORE, "logic [PTR_W-1:0]   head_q;")
LOOP_H = line_of(DCACHE, "for (int h = 0; h < NUM_HARTS; h++)")
STALE = line_of(DCACHE, "one LR/SC reservation")


def run(tmp_path: Path, text: str, *args: str, config: Path = CONFIG) -> int:
    md = tmp_path / "note.md"
    md.write_text(text)
    return cc.main(["--config", str(config), *args, str(md)])


def test_valid_fixture_citations(tmp_path, capsys):
    text = (
        "- Write: `dcache.sv:%d` [DRAIN_WRITE].\n"
        "- Pop: `dcache.sv:%d` [DRAIN_POP].\n"
        "- Per-hart: `dcache.sv:%d` [reservation_valid_q].\n"
        "- Full address: `dcache.sv:%d` [reservation_addr_q[sc_hart_i]].\n"
        "- Pop signal: `dcache.sv:%d` [`sb_pop`].\n"
        "- Head: `store_buffer.sv:%d` [head_q].\n"
        "- Intent: `dcache.sv:%d` [comment: Reservation model].\n"
        % (DW, DP, RV, RA, POP, HEAD, line_of(DCACHE, "Reservation model"))
    )
    assert run(tmp_path, text) == 0
    out = capsys.readouterr().out
    assert "7 citations, 0 broken" in out


def test_anchor_is_required(tmp_path, capsys):
    text = "- Bare: `dcache.sv:%d`.\n" % DW
    assert run(tmp_path, text) == 1
    assert "missing anchor" in capsys.readouterr().out
    assert run(tmp_path, text, "--allow-bare") == 0


def test_anchor_is_a_whole_word(tmp_path, capsys):
    text = "- Prefix is not a word: `dcache.sv:%d` [valid].\n" % RV
    assert run(tmp_path, text) == 1
    assert "anchor not on cited lines" in capsys.readouterr().out
    text = "- Full name: `dcache.sv:%d` [reservation_valid_q].\n" % RV
    assert run(tmp_path, text) == 0


def test_short_anchor_needs_backticks(tmp_path, capsys):
    text = "- Short: `dcache.sv:%d` [h].\n" % LOOP_H
    assert run(tmp_path, text) == 1
    assert "shorter than 3 characters" in capsys.readouterr().out
    text = "- Backticked short: `dcache.sv:%d` [`h`].\n" % LOOP_H
    assert run(tmp_path, text) == 0


def test_comment_only_match_is_reported(tmp_path, capsys):
    text = "- Stale comment: `dcache.sv:%d` [LR/SC].\n" % STALE
    assert run(tmp_path, text) == 1
    assert "anchor only in a comment" in capsys.readouterr().out


def test_comment_anchor_is_allowed(tmp_path):
    text = "- Intent: `dcache.sv:%d` [comment: LR/SC].\n" % STALE
    assert run(tmp_path, text) == 0


def test_block_comments_are_stripped(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "block.sv").write_text("/*\n * marker_in_comment\n */\nlogic marker_in_code;\n")
    cfg = tmp_path / "cfg.toml"
    cfg.write_text('[[sources]]\nname = "s"\npath = "src"\nsearch = ["."]\n')
    text = "- Comment: `block.sv:2` [marker_in_comment].\n"
    assert run(tmp_path, text, config=cfg) == 1
    text = "- Code: `block.sv:4` [marker_in_code].\n"
    assert run(tmp_path, text, config=cfg) == 0
    text = "- Explicit: `block.sv:2` [comment: marker_in_comment].\n"
    assert run(tmp_path, text, config=cfg) == 0


def test_hash_comments_are_stripped(tmp_path, capsys):
    src = tmp_path / "src"
    src.mkdir()
    for name in ("check.py", "conf.toml", "run.sh"):
        (src / name).write_text("# marker_in_comment\nx = 1\n")
    cfg = tmp_path / "cfg.toml"
    cfg.write_text('[[sources]]\nname = "s"\npath = "src"\nsearch = ["."]\n')
    text = (
        "- Python: `check.py:1` [marker_in_comment].\n"
        "- TOML: `conf.toml:1` [marker_in_comment].\n"
        "- Shell: `run.sh:1` [marker_in_comment].\n"
    )
    assert run(tmp_path, text, config=cfg) == 1
    out = capsys.readouterr().out
    assert out.count("anchor only in a comment") == 3


def test_filelist_slash_comments_are_stripped(tmp_path, capsys):
    src = tmp_path / "src"
    src.mkdir()
    (src / "defs.f").write_text("// FOO not defined: one hart\n# BAR not defined\n")
    cfg = tmp_path / "cfg.toml"
    cfg.write_text('[[sources]]\nname = "s"\npath = "src"\nsearch = ["."]\n')
    text = "- Slash: `defs.f:1` [FOO].\n- Hash: `defs.f:2` [BAR].\n"
    assert run(tmp_path, text, config=cfg) == 1
    out = capsys.readouterr().out
    assert out.count("anchor only in a comment") == 2


def test_c_comments_are_stripped(tmp_path, capsys):
    src = tmp_path / "src"
    src.mkdir()
    (src / "tb.c").write_text("// FOO not defined: one hart\n/* marker */\nint x;\n")
    cfg = tmp_path / "cfg.toml"
    cfg.write_text('[[sources]]\nname = "s"\npath = "src"\nsearch = ["."]\n')
    text = "- Line: `tb.c:1` [FOO].\n- Block: `tb.c:2` [marker].\n"
    assert run(tmp_path, text, config=cfg) == 1
    out = capsys.readouterr().out
    assert out.count("anchor only in a comment") == 2


def test_assembly_hash_comments_are_stripped(tmp_path, capsys):
    src = tmp_path / "src"
    src.mkdir()
    (src / "t.S").write_text("# asm_sig\naddi x0, x0, 0\n")
    (src / "u.s").write_text("# asm_low\nnop\n")
    cfg = tmp_path / "cfg.toml"
    cfg.write_text('[[sources]]\nname = "s"\npath = "src"\nsearch = ["."]\n')
    text = "- Upper: `t.S:1` [asm_sig].\n- Lower: `u.s:1` [asm_low].\n"
    assert run(tmp_path, text, config=cfg) == 1
    out = capsys.readouterr().out
    assert out.count("anchor only in a comment") == 2
    text = "- Code: `t.S:2` [addi].\n"
    assert run(tmp_path, text, config=cfg) == 0


def test_repo_relative_path_resolves_via_config_dir(tmp_path):
    text = "- Repo path: `rtl/dcache.sv:%d` [reservation_valid_q].\n" % RV
    assert run(tmp_path, text) == 0


def test_config_dir_fallback_rejects_outside(tmp_path, capsys):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "in.sv").write_text("logic inside_marker;\n")
    (tmp_path / "outside").mkdir()
    (tmp_path / "outside" / "out.sv").write_text("logic outside_marker;\n")
    cfg = tmp_path / "cfg.toml"
    cfg.write_text('[[sources]]\nname = "s"\npath = "src"\nsearch = ["."]\n')
    text = "- Outside: `outside/out.sv:1` [outside_marker].\n"
    assert run(tmp_path, text, config=cfg) == 1
    assert "file not found" in capsys.readouterr().out
    text = "- Escape: `src/../outside/out.sv:1` [outside_marker].\n"
    assert run(tmp_path, text, config=cfg) == 1
    assert "outside every source root" in capsys.readouterr().out


def test_non_file_tokens_are_not_citations(tmp_path, capsys):
    text = (
        "- Ternary: `a ? b:1`.\n"
        "- Time: `12:30`.\n"
        "- Host: `localhost:8080`.\n"
        "- Signal: `cnt:4`.\n"
        "- Valid: `dcache.sv:%d` [DRAIN_WRITE].\n" % DW
    )
    assert run(tmp_path, text) == 0
    out = capsys.readouterr().out
    assert "1 citations, 0 broken, 0 warnings" in out


def test_en_dash_range(tmp_path):
    text = "- Range: `dcache.sv:%d\u2013%d` [DRAIN_POP].\n" % (DW, DP)
    assert run(tmp_path, text) == 0


def test_broken_line_shows_cited_lines(tmp_path, capsys):
    text = "- Missing: `dcache.sv:%d` [DRAIN_WRITE].\n" % (DW - 1)
    assert run(tmp_path, text) == 1
    out = capsys.readouterr().out
    assert "`dcache.sv:%d`" % (DW - 1) in out


def test_dockerfile_warns_without_backticks(tmp_path, capsys):
    (tmp_path / "Dockerfile").write_text("FROM scratch\n")
    cfg = tmp_path / "cfg.toml"
    cfg.write_text('[[sources]]\nname = "s"\npath = "."\nsearch = ["."]\n')
    text = "- Plain: Dockerfile:1 [FROM].\n- Valid: `Dockerfile:1` [FROM].\n"
    assert run(tmp_path, text, config=cfg) == 0
    out = capsys.readouterr().out
    assert "WARN" in out and "Dockerfile:1" in out


def test_bracket_and_backticked_anchors(tmp_path):
    text = "- Bracket: `dcache.sv:%d` [reservation_addr_q[sc_hart_i]].\n" % RA
    assert run(tmp_path, text) == 0
    text = "- Backtick: `dcache.sv:%d` [`sb_pop`].\n" % POP
    assert run(tmp_path, text) == 0


def test_location_variants(tmp_path):
    text = (
        "- Column: `dcache.sv:%d:1` [DRAIN_WRITE].\n"
        "- Hash L: `dcache.sv#L%d` [DRAIN_WRITE].\n"
        "- Space: `dcache.sv: %d` [DRAIN_WRITE].\n"
        "- Prefix: `rtl:dcache.sv:%d` [DRAIN_WRITE].\n"
        % (DW, DW, DW, DW)
    )
    assert run(tmp_path, text) == 0


def test_bare_filename_with_column(tmp_path):
    text = "- Column: `dcache.sv:%d:3` [DRAIN_WRITE].\n" % DW
    assert run(tmp_path, text) == 0


def test_table_and_bold_anchor(tmp_path):
    text = (
        "| `dcache.sv:%d` | [DRAIN_WRITE] |\n"
        "- Bold: `dcache.sv:%d` **[DRAIN_WRITE]**\n" % (DW, DW)
    )
    assert run(tmp_path, text) == 0


def test_max_span(tmp_path, capsys):
    text = "- Wide: `dcache.sv:1-100` [DRAIN_WRITE].\n"
    assert run(tmp_path, text) == 1
    assert "wider than --max-span" in capsys.readouterr().out
    assert run(tmp_path, text, "--max-span", "100") == 0


def test_slack_default_is_zero(tmp_path, capsys):
    text = "- One line off: `dcache.sv:%d` [DRAIN_WRITE].\n" % (DW - 1)
    assert run(tmp_path, text) == 1
    assert "anchor not on cited lines" in capsys.readouterr().out
    assert run(tmp_path, text, "--slack", "1") == 0


def test_reversed_range(tmp_path, capsys):
    text = "- Reversed: `dcache.sv:%d-%d` [DRAIN_POP].\n" % (DP, DP - 1)
    assert run(tmp_path, text) == 1
    assert "reversed line range" in capsys.readouterr().out


def test_max_ranges(tmp_path, capsys):
    text = "- Many: `dcache.sv:1,3,5,7,9,11` [x].\n"
    assert run(tmp_path, text) == 1
    assert "more than --max-ranges" in capsys.readouterr().out


def test_zero_citations(tmp_path, capsys):
    assert run(tmp_path, "# Nothing here\n") == 1
    assert "no citations found" in capsys.readouterr().out
    assert run(tmp_path, "# Nothing here\n", "--allow-empty") == 0


def test_fenced_code_is_skipped(tmp_path, capsys):
    text = (
        "```\n"
        "- Broken: `dcache.sv:1` [DRAIN_WRITE].\n"
        "```\n"
        "- Good: `dcache.sv:%d` [DRAIN_POP].\n" % DP
    )
    assert run(tmp_path, text) == 0
    assert run(tmp_path, text, "--include-code") == 1


def test_unparsed_citation_warns(tmp_path, capsys):
    text = (
        "- No backticks: dcache.sv:%d [DRAIN_WRITE].\n"
        "- Valid: `dcache.sv:%d` [DRAIN_POP].\n" % (DW, DP)
    )
    assert run(tmp_path, text) == 0
    out = capsys.readouterr().out
    assert "WARN" in out
    assert "not in the strict form" in out
    assert run(tmp_path, text, "--strict") == 1


def test_extensionless_citation_warns(tmp_path, capsys):
    (tmp_path / "Makefile").write_text("all:\n\techo hi\n\techo bye\n")
    cfg = tmp_path / "cfg.toml"
    cfg.write_text('[[sources]]\nname = "s"\npath = "."\nsearch = ["."]\n')
    text = (
        "- Make: Makefile:3 [all].\n"
        "- Valid: `Makefile:3` [echo].\n"
    )
    assert run(tmp_path, text, config=cfg) == 0
    out = capsys.readouterr().out
    assert "WARN" in out and "Makefile:3" in out


def test_prefix_scoping(tmp_path, capsys):
    (tmp_path / "a").mkdir()
    (tmp_path / "ab").mkdir()
    (tmp_path / "a" / "only.sv").write_text("logic only_a;\n")
    (tmp_path / "ab" / "only.sv").write_text("logic only_ab;\n")
    cfg = tmp_path / "cfg.toml"
    cfg.write_text(
        '[[sources]]\nname = "a"\npath = "a"\nsearch = ["."]\n'
        '[[sources]]\nname = "ab"\npath = "ab"\nsearch = ["."]\n'
    )
    text = "- Prefix: `a:only.sv:1` [only_a].\n"
    assert run(tmp_path, text, config=cfg) == 0
    text = "- Bare: `only.sv:1` [only_a].\n"
    assert run(tmp_path, text, config=cfg) == 1
    out = capsys.readouterr().out
    assert "ambiguous file name" in out
    assert "a:only.sv" in out


def test_outside_and_absolute_paths(tmp_path, capsys):
    text = "- Absolute: `/etc/hostname.txt:1` [hostname].\n"
    assert run(tmp_path, text) == 1
    assert "absolute paths are not allowed" in capsys.readouterr().out
    text = "- Outside: `../../../../etc/hostname.txt:1` [hostname].\n"
    assert run(tmp_path, text) == 1
    assert "outside every source root" in capsys.readouterr().out


def test_exclude_list(tmp_path, capsys):
    (tmp_path / "src").mkdir()
    (tmp_path / "build").mkdir()
    (tmp_path / "src" / "dup.sv").write_text("logic src_only;\n")
    (tmp_path / "build" / "dup.sv").write_text("logic build_only;\n")
    cfg = tmp_path / "cfg.toml"
    cfg.write_text('[[sources]]\nname = "s"\npath = "."\nsearch = ["src", "build"]\n')
    text = "- Bare: `dup.sv:1` [src_only].\n"
    assert run(tmp_path, text, config=cfg) == 0
    text = "- Direct: `build/dup.sv:1` [build_only].\n"
    assert run(tmp_path, text, config=cfg) == 1
    assert "excluded" in capsys.readouterr().out


def test_missing_source_root_warns(tmp_path, capsys):
    cfg = tmp_path / "cfg.toml"
    cfg.write_text('[[sources]]\nname = "s"\npath = "missing"\nsearch = ["."]\n')
    assert run(tmp_path, "# empty\n", "--allow-empty", config=cfg) == 0
    assert "source root does not exist" in capsys.readouterr().err


def test_root_resolves_against_cwd(tmp_path, monkeypatch):
    root = tmp_path / "root"
    root.mkdir()
    (root / "file.sv").write_text("logic marker;\n")
    md = tmp_path / "note.md"
    md.write_text("- Root: `file.sv:1` [marker].\n")
    monkeypatch.chdir(tmp_path)
    assert cc.main(["--root", "root", "note.md"]) == 0


def test_config_errors_exit_2(tmp_path, capsys):
    md = tmp_path / "note.md"
    md.write_text("- `dcache.sv:%d` [DRAIN_WRITE].\n" % DW)
    assert cc.main(["--config", str(tmp_path / "nope.toml"), str(md)]) == 2
    bad = tmp_path / "bad.toml"
    bad.write_text("not toml [[[\n")
    assert cc.main(["--config", str(bad), str(md)]) == 2
    nopath = tmp_path / "nopath.toml"
    nopath.write_text('[[sources]]\nname = "x"\n')
    assert cc.main(["--config", str(nopath), str(md)]) == 2
    assert cc.main(["--config", str(CONFIG), str(tmp_path / "missing.md")]) == 2
    err = capsys.readouterr().err
    assert "config file not found" in err
    assert "invalid TOML" in err
    assert "missing 'path'" in err
    assert "no such file" in err


def test_missing_toml_library_exits_2(tmp_path, monkeypatch, capsys):
    md = tmp_path / "note.md"
    md.write_text("- `dcache.sv:%d` [DRAIN_WRITE].\n" % DW)
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name in ("tomllib", "tomli"):
            raise ModuleNotFoundError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    assert cc.main(["--config", str(CONFIG), str(md)]) == 2
    assert "need Python 3.11+" in capsys.readouterr().err


def test_slack_is_validated(tmp_path):
    md = tmp_path / "note.md"
    md.write_text("- `dcache.sv:%d` [DRAIN_WRITE].\n" % DW)
    with pytest.raises(SystemExit) as exc:
        cc.main(["--config", str(CONFIG), "--slack", "11", str(md)])
    assert exc.value.code == 2


def test_source_prefixed_filenames_starting_with_l_or_digit(tmp_path):
    src = tmp_path / "rtl"
    src.mkdir()
    (src / "lsu.sv").write_text("logic lsu_sig;\n")
    (src / "L1_cache.sv").write_text("logic l1_sig;\n")
    (src / "01_top.sv").write_text("logic top_sig;\n")
    cfg = tmp_path / "cfg.toml"
    cfg.write_text('[[sources]]\nname = "rtl"\npath = "rtl"\nsearch = ["."]\n')
    text = (
        "- Lower l: `rtl:lsu.sv:1` [lsu_sig].\n"
        "- Upper L: `rtl:L1_cache.sv:1` [l1_sig].\n"
        "- Digit: `rtl:01_top.sv:1` [top_sig].\n"
        "- With column: `rtl:lsu.sv:1:3` [lsu_sig].\n"
    )
    assert run(tmp_path, text, config=cfg) == 0


def test_github_style_line_ranges(tmp_path):
    text = (
        "- Hash range: `dcache.sv#L%d-L%d` [DRAIN_POP].\n"
        "- Colon range: `dcache.sv:L%d-L%d` [DRAIN_WRITE].\n"
        "- Multi range: `dcache.sv:L%d,L%d` [DRAIN_POP].\n"
        % (DW, DP, DW, DP, DW, DP)
    )
    assert run(tmp_path, text) == 0


def test_empty_anchor_reported_distinctly(tmp_path, capsys):
    text = "- Empty: `dcache.sv:%d` [].\n" % DW
    assert run(tmp_path, text) == 1
    out = capsys.readouterr().out
    assert "empty anchor" in out
    assert "missing anchor" not in out


def test_yaml_and_dockerfile_comments_are_stripped(tmp_path, capsys):
    src = tmp_path / "src"
    src.mkdir()
    (src / "case.yaml").write_text("# yaml_comment\nname: case\n")
    (src / "Dockerfile").write_text("# docker_comment\nFROM scratch\n")
    cfg = tmp_path / "cfg.toml"
    cfg.write_text('[[sources]]\nname = "s"\npath = "src"\nsearch = ["."]\n')
    text = (
        "- YAML: `case.yaml:1` [yaml_comment].\n"
        "- Docker: `Dockerfile:1` [docker_comment].\n"
    )
    assert run(tmp_path, text, config=cfg) == 1
    out = capsys.readouterr().out
    assert out.count("anchor only in a comment") == 2
