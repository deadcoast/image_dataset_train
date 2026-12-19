import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows desktop launcher")


def test_repeat_launch_reuses_window_and_releases_lock(tmp_path, monkeypatch):
    pytest.importorskip("tkinter")
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    import trainime_home as ui

    monkeypatch.setattr(ui, "HOME", tmp_path)
    dropped = tmp_path / "Training images"
    dropped.mkdir()
    # Block Tk construction even if the guard regresses.
    other = """
import sys
from pathlib import Path
from unittest.mock import patch
from trainime_home import Home
with patch('tkinter.Tk.__init__', side_effect=AssertionError('duplicate window')):
    for _ in range(16):
        try:
            Home(dropped=Path(sys.argv[1]))
        except SystemExit as exit_status:
            assert exit_status.code == 0
        else:
            raise AssertionError('unexpected second instance')
"""
    with ui.claim_window(tmp_path):
        subprocess.run(
            [sys.executable, "-B", "-c", other, str(dropped)],
            cwd=scripts,
            env=dict(os.environ, TRAINIME_HOME=str(tmp_path)),
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=10,
            check=True,
        )
        owner = Mock(training=None, comparison=None)
        owner.grab_current.return_value = None
        ui.Home._check_launch(owner)
        ui.Home._check_launch(owner)
        owner.new_run.assert_called_once_with(dropped=dropped)
        owner.lift.assert_called_once()

    with ui.claim_window(tmp_path):
        assert not (tmp_path / "window.request").exists()
