import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "bills.example.json"


@pytest.fixture
def datafile(tmp_path):
    p = tmp_path / "data" / "bills.json"
    p.parent.mkdir()
    shutil.copy(EXAMPLE, p)
    p.chmod(0o600)
    return p


@pytest.fixture
def run(datafile, capsys):
    from dagztagz_bills.cli import main

    def _run(*argv, file=None, today="2026-12-02", stdin=None, monkeypatch=None):
        args = list(argv)
        if monkeypatch is not None and stdin is not None:
            import io

            monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
        code = main(["--file", str(file or datafile), "--today", today, *args])
        cap = capsys.readouterr()
        return code, cap.out, cap.err

    return _run
