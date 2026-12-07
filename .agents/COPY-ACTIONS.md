# Copy dataset paths and commands

The report reviewer can copy the current QA folder, saved publication output
paths, training export and selected receipt folder. Review and trainer-import
commands offer PowerShell and POSIX shell choices. The copied text belongs to
the displayed selection; copying does not run a command or save a review.

Choose **Copy** beside the value. A successful browser clipboard write reports
**Copied**. If the browser cannot write to the clipboard, the value remains in
a read-only text field with instructions to copy it manually. Keyboard users
can focus the field and use their usual copy shortcut. Changing a selection,
shell or view clears pending feedback so an earlier request cannot report
success for a different value. Copy actions preserve unsaved review drafts.

Unavailable actions stay unavailable. Saved publication paths remain available
when reconnecting, under the existing saved-output status. They identify saved
locations; they do not establish current filesystem integrity. A receipt path
always belongs to the explicitly selected receipt, including historical receipts.

## Terminal and structured output

Preparation, collection, recovery and review commands use a shared value with
`argv`, `environment`, `powershell` and `posix` fields. Labels and existing fields
such as preparation's `command` and collection records' `args` are retained.
`command` remains the PowerShell form for compatibility. Ordinary terminal
output chooses PowerShell on Windows and POSIX elsewhere; JSON retains both.

Arguments are rendered from their individual values, including spaces,
apostrophes, Unicode and shell metacharacters. Environment overrides are
explicit and scoped to the launched child process. PowerShell uses a native
process launcher when environment overrides or argument shapes require it;
the caller's environment remains unchanged. These generated commands target
native executables such as `dataset` and `trainime`.

Paste the shell forms directly into a terminal. PowerShell's native fallback
passes through terminal output; capturing it in a PowerShell pipeline or variable
is outside this contract. Programmatic callers should use `argv` and `environment`.
PowerShell resolves the executable in the caller's context before applying child
environment overrides; current application actions override only `TRAINIME_HOME`.

The commands keep the existing source, workspace, job, run, receipt and hash
selectors. Copying supplies no new permission, chooses no other job and performs
no filesystem cleanup. Running a copied command later still uses that command's
normal identity and integrity checks. Review, trainer import, model quality and
human dataset acceptance remain separate.
