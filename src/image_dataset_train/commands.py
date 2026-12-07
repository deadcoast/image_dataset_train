"""Copyable values for native CLI commands; rendering never executes them."""

from __future__ import annotations

import os
import re
import shlex
import subprocess
from collections.abc import Iterable, Mapping


def _text(value) -> str:
    value = str(value)
    if "\0" in value:
        raise ValueError("Command values cannot contain NUL characters")
    return value


def _powershell_argument(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _powershell_process(argv: list[str], environment: dict[str, str]) -> str:
    """Preserve native argv on Windows PowerShell 5 and modern PowerShell.

    The child environment dictionary avoids changing the caller's environment,
    including the empty-versus-absent behavior of older PowerShell versions.
    """
    quote = _powershell_argument
    lines = [
        "$ErrorActionPreference = 'Stop'",
        "$__dataset_start = New-Object System.Diagnostics.ProcessStartInfo",
        "$__dataset_start.UseShellExecute = $false",
        "$__dataset_location = Get-Location",
        "if ($__dataset_location.Provider.Name -ne 'FileSystem') {",
        "    throw 'Choose a filesystem working directory for this native command.'",
        "}",
        "$__dataset_start.WorkingDirectory = $__dataset_location.ProviderPath",
        "$__dataset_application = $ExecutionContext.SessionState.InvokeCommand.GetCommand("
        + quote(argv[0])
        + ", [System.Management.Automation.CommandTypes]::Application)",
        "if ($null -eq $__dataset_application) {",
        f"    throw {quote('Native executable unavailable: ' + argv[0])}",
        "}",
        "$__dataset_start.FileName = $__dataset_application.Path",
        "if ($null -ne $__dataset_start.PSObject.Properties['ArgumentList']) {",
        *[f"    $__dataset_start.ArgumentList.Add({quote(value)})" for value in argv[1:]],
        "} else {",
        f"    $__dataset_start.Arguments = {quote(subprocess.list2cmdline(argv[1:]))}",
        "}",
        *[
            f"$__dataset_start.EnvironmentVariables[{quote(key)}] = {quote(value)}"
            for key, value in environment.items()
        ],
        "$__dataset_process = $null",
        "try {",
        "    $__dataset_process = [System.Diagnostics.Process]::Start($__dataset_start)",
        "    $__dataset_process.WaitForExit()",
        "    $global:LASTEXITCODE = $__dataset_process.ExitCode",
        "} finally {",
        "    if ($null -ne $__dataset_process) { $__dataset_process.Dispose() }",
        "}",
    ]
    return "& {\n" + "\n".join("    " + line for line in lines) + "\n}"


def command_value(
    argv: Iterable,
    *,
    environment: Mapping | None = None,
    label=None,
    scope=None,
) -> dict:
    """Snapshot exact tokens and command-local environment for two shell forms.

    Generated commands target native dataset/trainime/Python executables, not
    shell aliases or functions. ``LASTEXITCODE`` carries the native child status
    in PowerShell; launching an unavailable executable raises a shell error.
    """
    if isinstance(argv, (str, bytes)):
        raise ValueError("Command argv must be a sequence of tokens")
    arguments = [_text(value) for value in argv]
    if not arguments or not arguments[0]:
        raise ValueError("Command argv requires a nonempty executable")
    overrides = {_text(key): _text(value) for key, value in dict(environment or {}).items()}
    if any(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key) is None for key in overrides):
        raise ValueError("Command environment names must be portable variable identifiers")
    if len({key.casefold() for key in overrides}) != len(overrides):
        raise ValueError("Command environment names must be distinct on Windows")
    powershell = (
        _powershell_process(arguments, overrides)
        if overrides
        or any(
            not value
            or '"' in value
            or value.endswith("\\")
            and any(character.isspace() for character in value)
            for value in arguments
        )
        else "& " + " ".join(map(_powershell_argument, arguments))
    )
    result = {
        "argv": arguments,
        "environment": overrides,
        "powershell": powershell,
        "posix": " ".join(
            [
                *(f"{key}={shlex.quote(value)}" for key, value in overrides.items()),
                shlex.join(arguments),
            ]
        ),
    }
    if label is not None:
        result["label"] = label
    if scope is not None:
        result["scope"] = scope
    return result


def native_command(value: Mapping, *, platform: str | None = None) -> str:
    """Select a supplied shell form without parsing or reconstructing its tokens."""
    platform = os.name if platform is None else platform
    if platform not in {"nt", "posix"}:
        raise ValueError("Choose nt or posix command rendering")
    return value["powershell" if platform == "nt" else "posix"]


def display_command(value: Mapping, escape=str, *, platform: str | None = None) -> str:
    """Keep generated script line breaks while retaining a CLI's control escaping."""
    return "\n".join(escape(line) for line in native_command(value, platform=platform).split("\n"))
