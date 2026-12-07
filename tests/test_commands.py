"""Exact command values, native shell replay and compatibility projections."""

import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from image_dataset_train.commands import command_value, display_command, native_command


@pytest.mark.parametrize(
    "arguments",
    [
        ["dataset", "status", "artist's folder 日本語", "--job", "exact-job"],
        ["dataset", "review", "", 'literal "quotes"', 'slash\\"quote', "tail\\"],
        ["dataset", "review", "$literal; & | `tick` %PATH%", "line\nfeed", "tab\tvalue"],
    ],
)
def test_command_tokens_are_detached_and_posix_round_trip(arguments):
    original = list(arguments)
    value = command_value(arguments, label="Exact action", scope="Checked selection")
    assert value["argv"] == original
    assert shlex.split(value["posix"]) == original
    assert value["environment"] == {}
    arguments.append("changed")
    value["argv"].append("observer-only")
    assert command_value(original)["argv"] == original
    assert value["label"] == "Exact action" and value["scope"] == "Checked selection"


def test_environment_is_explicit_detached_and_command_scoped():
    environment = {"TRAINIME_HOME": "artist's home 日本語; $literal", "QOL13_EMPTY": ""}
    value = command_value(["dataset", "recovery"], environment=environment)
    assert value["environment"] == environment
    assert shlex.split(value["posix"]) == [
        *(f"{key}={item}" for key, item in environment.items()),
        "dataset",
        "recovery",
    ]
    assert ".EnvironmentVariables[" in value["powershell"]
    assert "$env:" not in value["powershell"]
    environment["TRAINIME_HOME"] = "changed"
    assert value["environment"]["TRAINIME_HOME"] != "changed"


@pytest.mark.parametrize("argv", [[], [""], "dataset status", ["dataset", "nul\0value"]])
def test_invalid_native_tokens_are_rejected(argv):
    with pytest.raises(ValueError):
        command_value(argv)


@pytest.mark.parametrize(
    "environment",
    [
        {"A;throw": "bad"},
        {"A\nB": "bad"},
        {"1NAME": "bad"},
        {"A": "bad\0value"},
        {"NAME": "first", "name": "second"},
    ],
)
def test_invalid_or_ambiguous_environment_is_rejected(environment):
    with pytest.raises(ValueError):
        command_value(["dataset"], environment=environment)


def test_native_selection_and_generated_script_line_breaks():
    value = command_value(["dataset", ""], environment={"TRAINIME_HOME": "selected"})
    assert native_command(value, platform="nt") == value["powershell"]
    assert native_command(value, platform="posix") == value["posix"]
    assert (
        display_command(value, lambda line: line.replace("\t", r"\x09"), platform="nt")
        == value["powershell"]
    )
    with pytest.raises(ValueError):
        native_command(value, platform="unsupported")


def test_legacy_command_fields_preserve_tokens_and_simple_shell_text(tmp_path):
    from image_dataset_train.collection_catalog_cli import _commands as collection_command
    from image_dataset_train.preparation_cli import _command as preparation_command
    from image_dataset_train.qa import _commands as qa_command
    from image_dataset_train.recovery_catalog_cli import _command as recovery_command
    from image_dataset_train.review_selection import command as review_command

    argv = ["dataset", "status", str(tmp_path / "artist's 日本語"), "--job", "exact-job"]
    expected = "& " + " ".join("'" + item.replace("'", "''") + "'" for item in argv)
    for value in (qa_command(argv), recovery_command(argv), review_command("Inspect", argv)):
        assert value["powershell"] == expected
        assert value["argv"] == argv
        assert value["environment"] == {}
        assert shlex.split(value["posix"]) == argv
    assert preparation_command(*argv) == expected
    record = {
        "path": str(tmp_path),
        "stage": "qa",
        "id": "exact-record",
        "run_sha256": "a" * 64,
    }
    value = collection_command({"id": "exact-collection"}, record)
    assert value["args"] == value["argv"]
    assert value["argv"][-4:] == ["--run", "exact-record", "--expected-sha256", "a" * 64]


def _ps_quote(value):
    return "'" + str(value).replace("'", "''") + "'"


@pytest.fixture
def native_fixture(tmp_path):
    cwd = tmp_path / "cwd 日本語's"
    cwd.mkdir()
    program = tmp_path / "emit 日本語's.py"
    program.write_text(
        "import json, os, sys\n"
        "print(json.dumps({'argv':sys.argv[1:],'cwd':os.getcwd(),"
        "'inherited':os.environ.get('QOL13_PARENT'),"
        "'override':os.environ.get('QOL13_OVERRIDE'),"
        "'empty':os.environ.get('QOL13_EMPTY'),"
        "'absent':os.environ.get('QOL13_ABSENT')}, ensure_ascii=False))\n"
        "print('child stderr', file=sys.stderr)\n"
        "raise SystemExit(7)\n",
        encoding="utf-8",
    )
    environment = dict(os.environ)
    environment.update(QOL13_PARENT="inherited", QOL13_OVERRIDE="parent", QOL13_EMPTY="parent")
    environment.pop("QOL13_ABSENT", None)
    return cwd, program, environment


@pytest.mark.skipif(os.name != "nt", reason="Windows native argument boundary")
@pytest.mark.parametrize("shell", ["powershell", "pwsh"])
@pytest.mark.parametrize("mode", ["simple", "special", "trailing", "environment"])
def test_powershell_native_argv_environment_cwd_and_exit(native_fixture, tmp_path, shell, mode):
    executable = shutil.which(shell)
    if executable is None:
        pytest.skip(f"{shell} is unavailable")
    cwd, program, environment = native_fixture
    if mode == "simple":
        arguments = ["ordinary", "artist's folder 日本語", "$literal; & | `tick` %PATH%", "tail\\"]
    elif mode == "trailing":
        arguments = ["space trailing \\", "tab\ttrailing\\\\"]
    else:
        arguments = [
            "",
            'literal "quotes"',
            'slash\\"quote',
            "tail\\",
            "$literal; & | `tick`",
            "日本語",
        ]
    overrides = (
        {"QOL13_OVERRIDE": "child's 日本語", "QOL13_EMPTY": ""} if mode == "environment" else {}
    )
    value = command_value(
        [sys.executable, "-X", "utf8", str(program), *arguments], environment=overrides
    )
    script = tmp_path / f"replay-{shell}-{mode}.ps1"
    script.write_text(
        "$ErrorActionPreference = 'Stop'\n"
        "[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)\n"
        f"Set-Location -LiteralPath {_ps_quote(cwd)}\n"
        + value["powershell"]
        + "\n$childExit = $LASTEXITCODE\n"
        "[Console]::Error.WriteLine('PARENT ' + (@{"
        "override=$env:QOL13_OVERRIDE; empty=$env:QOL13_EMPTY;"
        "absent=(Test-Path -LiteralPath Env:QOL13_ABSENT)} | ConvertTo-Json -Compress))\n"
        "exit $childExit\n",
        encoding="utf-8-sig",
    )
    result = subprocess.run(
        [
            executable,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
        ],
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    assert result.returncode == 7, result.stderr
    actual = json.loads(result.stdout)
    assert actual["argv"] == arguments
    assert Path(actual["cwd"]) == cwd
    assert actual["inherited"] == "inherited"
    assert actual["override"] == overrides.get("QOL13_OVERRIDE", "parent")
    assert actual["empty"] == overrides.get("QOL13_EMPTY", "parent")
    assert actual["absent"] is None
    assert "child stderr" in result.stderr
    parent = json.loads(result.stderr.split("PARENT ", 1)[1])
    assert parent == {"override": "parent", "empty": "parent", "absent": False}


@pytest.mark.skipif(os.name != "nt", reason="Windows native command resolution")
@pytest.mark.parametrize("shell", ["powershell", "pwsh"])
def test_native_launch_failure_does_not_change_parent_environment(tmp_path, shell):
    executable = shutil.which(shell)
    if executable is None:
        pytest.skip(f"{shell} is unavailable")
    value = command_value(
        ["qol13-nonexistent-native-program", ""], environment={"QOL13_PARENT": "child"}
    )
    script = tmp_path / f"failure-{shell}.ps1"
    script.write_text(
        "$env:QOL13_PARENT = 'parent'\ntry {\n"
        + value["powershell"]
        + "\nthrow 'Unexpected launch success'\n} catch {\n"
        "if ($env:QOL13_PARENT -ne 'parent') { throw 'Changed parent environment' }\n"
        "[Console]::WriteLine($_.Exception.Message)\nexit 3\n}\n",
        encoding="utf-8-sig",
    )
    result = subprocess.run(
        [
            executable,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    assert result.returncode == 3
    assert "Native executable unavailable" in result.stdout


def test_posix_native_argv_and_child_environment(native_fixture):
    executable = (
        Path("C:/Program Files/Git/bin/bash.exe")
        if os.name == "nt"
        else Path(shutil.which("sh") or "")
    )
    if not executable.is_file():
        pytest.skip("POSIX shell is unavailable")
    cwd, program, environment = native_fixture
    arguments = [
        "",
        'literal "quotes"',
        'slash\\"quote',
        "tail\\",
        "$literal; & | `tick`",
        "日本語",
    ]
    value = command_value(
        [Path(sys.executable).as_posix(), "-X", "utf8", program.as_posix(), *arguments],
        environment={"QOL13_OVERRIDE": "child's 日本語", "QOL13_EMPTY": ""},
    )
    result = subprocess.run(
        [str(executable), "-c", value["posix"]],
        cwd=cwd,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    assert result.returncode == 7, result.stderr
    actual = json.loads(result.stdout)
    assert actual["argv"] == arguments
    assert Path(actual["cwd"]) == cwd
    assert actual["inherited"] == "inherited"
    assert actual["override"] == "child's 日本語" and actual["empty"] == ""
    assert actual["absent"] is None
