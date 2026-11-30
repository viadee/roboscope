"""EXEC.3/EXEC.7: resolver emits validated advanced args + curated PreRunModifiers."""

import pytest

from roboscope.run_resolver import (
    AdvancedArgError,
    build_robot_argv,
    resolve_run_spec,
    robot_flag_args,
)


def test_advanced_args_emitted_before_target():
    spec = resolve_run_spec(target_path="suite.robot", advanced_args=["--randomize", "all"])
    flags = robot_flag_args(spec)
    assert flags[-3:] == ["--randomize", "all", "suite.robot"]


def test_prerun_modifier_emitted_as_flag():
    spec = resolve_run_spec(
        target_path="s.robot",
        prerun_modifiers=["pkg.Mod:arg1", "Other"],
    )
    argv = build_robot_argv(spec, python="python", output_dir="/output")
    assert "--prerunmodifier" in argv
    assert argv.count("--prerunmodifier") == 2
    i = argv.index("--prerunmodifier")
    assert argv[i + 1] == "pkg.Mod:arg1"


def test_prerun_modifier_is_separate_from_denied_advanced_args():
    # --prerunmodifier is denied in freeform args but allowed via the curated channel.
    with pytest.raises(AdvancedArgError):
        resolve_run_spec(target_path="s.robot", advanced_args=["--prerunmodifier", "x"])
    # ...while the dedicated channel is fine.
    spec = resolve_run_spec(target_path="s.robot", prerun_modifiers=["x"])
    assert spec.prerun_modifiers == ("x",)


@pytest.mark.parametrize(
    "token",
    [
        # Code-loading flags absent from the original long-only deny-list.
        "--variablefile",  # imports + RUNS a Python file
        "--argumentfile",  # reads further CLI args (incl --listener) from a file
        # RF short aliases for owned/denied long flags (case-sensitive).
        "-V",  # --variablefile
        "-A",  # --argumentfile
        "-P",  # --pythonpath
        "-d",  # --outputdir (owned)
        "-o",  # --output (owned)
        "-l",  # --log (owned)
        # Unambiguous long-option abbreviations RF would expand.
        "--listen",  # --listener
        "--prerunmod",  # --prerunmodifier
        "--variablef",  # --variablefile (past the --variable collision point)
        "--outp",  # --output / --outputdir (owned)
        # The =-joined form must be caught too.
        "--variablefile=/tmp/evil.py",
        # code-review 2026-07-19: RF matches long options case- AND
        # hyphen/underscore-insensitively, and short options take an ATTACHED
        # value — none of which an exact-lowercase-string deny-list catches.
        "--Listener",  # capitalised long
        "--LISTENER",
        "--python-path",  # hyphenated (RF strips it)
        "--Python_Path",  # underscore + case
        "--Variable-File",
        "-Px",  # attached-value short forms
        "-P/tmp/evil",
        "-Vx.py",
        "-Aargs.txt",
        "--Listen",  # capitalised abbreviation
        # V15.1: xunit is produced post hoc by rebot, never by a run.
        "--xunit",
        "-x",
    ],
)
def test_advanced_args_reject_code_loading_vectors(token):
    # code-review 2026-06-24 + 2026-07-19: the deny-list must cover short
    # aliases (incl. attached values), --variablefile/--argumentfile,
    # abbreviations, AND case/hyphen variants — not just exact lowercase longs.
    with pytest.raises(AdvancedArgError):
        resolve_run_spec(target_path="s.robot", advanced_args=[token])


@pytest.mark.parametrize(
    "token",
    [
        "--randomize",  # benign Z3 flag
        "--name",  # benign
        "--variable",  # the safe variable setter — must NOT be caught by the
        # --variablefile abbreviation check (RF resolves the exact match first)
        "-v",  # lowercase short --variable (safe), distinct from -V
    ],
)
def test_advanced_args_allow_safe_flags(token):
    # No exception — these are not owned/denied/abbreviations of controlled flags.
    spec = resolve_run_spec(target_path="s.robot", advanced_args=[token])
    assert token in spec.advanced_args


def test_prerebot_modifier_emitted_as_flag():
    # EXEC.10: post-execution modifier hook (result model).
    spec = resolve_run_spec(target_path="s.robot", prerebot_modifiers=["pkg.Tms:url"])
    flags = robot_flag_args(spec)
    assert "--prerebotmodifier" in flags
    assert flags[flags.index("--prerebotmodifier") + 1] == "pkg.Tms:url"


def test_pythonpath_and_variablefile_repo_confined(tmp_path):
    # EXEC.10: file-based levers are resolved + confined to the repo tree.
    (tmp_path / "libs").mkdir()
    (tmp_path / "vars.py").write_text("X = 1\n")
    spec = resolve_run_spec(
        target_path="s.robot",
        python_paths=["libs"],
        variable_files=["vars.py"],
        repo_root=str(tmp_path),
    )
    flags = robot_flag_args(spec)
    assert "--pythonpath" in flags and "--variablefile" in flags
    # emitted as absolute, repo-confined paths
    assert flags[flags.index("--pythonpath") + 1] == str((tmp_path / "libs").resolve())
    assert flags[flags.index("--variablefile") + 1] == str((tmp_path / "vars.py").resolve())


@pytest.mark.parametrize("escaping", ["../outside", "/etc/passwd", "libs/../../oops"])
def test_pythonpath_escaping_repo_is_rejected(tmp_path, escaping):
    with pytest.raises(AdvancedArgError):
        resolve_run_spec(target_path="s.robot", python_paths=[escaping], repo_root=str(tmp_path))


def test_file_lever_without_repo_root_fails_closed():
    with pytest.raises(AdvancedArgError):
        resolve_run_spec(target_path="s.robot", variable_files=["vars.py"], repo_root=None)


def test_parity_holds_with_advanced_config():
    spec = resolve_run_spec(
        target_path="s.robot",
        advanced_args=["--randomize", "all"],
        prerun_modifiers=["pkg.Mod"],
    )
    sub = build_robot_argv(spec, python="/venv/bin/python", output_dir="/host/out")
    dock = build_robot_argv(spec, python="python", output_dir="/output")

    def flags_only(argv):
        rest = argv[1:]
        j = rest.index("--outputdir")
        del rest[j : j + 2]
        return rest

    assert flags_only(sub) == flags_only(dock)


def test_build_robot_argv_never_emits_xunit():
    # V15.1 seam pin: JUnit export is a post-hoc rebot call, not a run flag.
    spec = resolve_run_spec(target_path="s.robot", advanced_args=["--randomize", "all"])
    argv = build_robot_argv(spec, python="python", output_dir="/out")
    assert "--xunit" not in argv and "-x" not in argv


def test_dry_run_is_a_resolver_lever():
    # Ticket #81: Robot Framework's own --dryrun, emitted only when asked for.
    plain = resolve_run_spec(target_path="s.robot")
    assert "--dryrun" not in build_robot_argv(plain, python="python", output_dir="/out")
    spec = resolve_run_spec(target_path="s.robot", dry_run=True)
    assert spec.audit_payload["robot_flags"][0] == "--dryrun"
