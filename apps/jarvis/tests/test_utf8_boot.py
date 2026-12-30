"""arda.utf8_boot — ASCII locale'de bile open() UTF-8'e dönmeli."""
from __future__ import annotations

import locale
import os
import subprocess
import sys
from pathlib import Path

import pytest

from arda.utf8_boot import ensure_path, ensure_utf8


@pytest.fixture(autouse=True)
def _restore_locale():
    saved = locale.setlocale(locale.LC_CTYPE)
    yield
    try:
        locale.setlocale(locale.LC_CTYPE, saved)
    except locale.Error:
        pass


def _try_set(loc: str) -> bool:
    try:
        locale.setlocale(locale.LC_CTYPE, loc)
        return True
    except locale.Error:
        return False


_SKIP_NO_C_LOCALE = 77


def test_ensure_utf8_recovers_from_ascii(tmp_path):
    # Run in a fresh interpreter so PEP 538 (locale coercion) and PEP 540
    # (UTF-8 mode, decided at startup from the parent shell locale) cannot
    # mask or break the C-locale precondition.
    cfg = tmp_path / "cfg.json"
    cfg.write_text('{"x": "em—dash — ş ı"}', encoding="utf-8")
    app_root = Path(__file__).resolve().parents[1]

    env = os.environ.copy()
    env.pop("LC_ALL", None)
    env["LC_CTYPE"] = "C"
    env["LANG"] = "C"
    env["PYTHONUTF8"] = "0"
    env["PYTHONCOERCECLOCALE"] = "0"

    script = (
        "import locale, sys\n"
        "sys.path.insert(0, sys.argv[2])\n"
        "from arda.utf8_boot import ensure_utf8\n"
        "try:\n"
        '    locale.setlocale(locale.LC_CTYPE, "C")\n'
        "except locale.Error:\n"
        f"    sys.exit({_SKIP_NO_C_LOCALE})\n"
        "if sys.flags.utf8_mode != 0:\n"
        '    raise AssertionError(f"expected utf8_mode=0, got {sys.flags.utf8_mode}")\n'
        'before = (locale.getpreferredencoding(False) or "").lower()\n'
        'if "utf-8" in before or "utf8" in before:\n'
        '    raise AssertionError(f"expected non-UTF-8 encoding in C locale, got {before!r}")\n'
        "ensure_utf8()\n"
        'after = (locale.getpreferredencoding(False) or "").lower()\n'
        'if "utf-8" not in after and "utf8" not in after:\n'
        '    raise AssertionError(f"expected UTF-8 encoding after ensure_utf8(), got {after!r}")\n'
        "with open(sys.argv[1]) as fh:\n"
        "    text = fh.read()\n"
        'if "\\u2014" not in text:\n'
        '    raise AssertionError(f"expected em-dash in decoded text, got {text!r}")\n'
    )

    result = subprocess.run(
        [sys.executable, "-X", "utf8=0", "-c", script, str(cfg), str(app_root)],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=False,
    )
    if result.returncode == _SKIP_NO_C_LOCALE:
        pytest.skip("C locale bu sistemde yok")
    assert result.returncode == 0, (
        f"subprocess failed (exit {result.returncode})\n"
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )


def test_ensure_utf8_idempotent_when_already_utf8():
    if not _try_set("en_US.UTF-8"):
        pytest.skip("UTF-8 locale bu sistemde yok")
    ensure_utf8()  # patlamamalı, no-op
    assert "utf-8" in (locale.getpreferredencoding(False) or "").lower()


def test_ensure_utf8_exports_lang_for_children(monkeypatch):
    """LANG yoksa (.app durumu) env'e UTF-8 LANG yazılmalı → pbcopy/paste Türkçe'yi bozmasın."""
    monkeypatch.delenv("LANG", raising=False)
    monkeypatch.delenv("LC_CTYPE", raising=False)
    ensure_utf8()
    assert "utf-8" in os.environ.get("LANG", "").lower()


def test_ensure_utf8_keeps_existing_utf8_lang(monkeypatch):
    """Zaten UTF-8 LANG varsa ezilmemeli."""
    monkeypatch.setenv("LANG", "tr_TR.UTF-8")
    ensure_utf8()
    assert os.environ["LANG"] == "tr_TR.UTF-8"


def test_ensure_path_adds_existing_dir(tmp_path, monkeypatch):
    """Var olan araç dizini minimal PATH'e eklenmeli (GUI ffmpeg tuzağı)."""
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    ensure_path(extra=(str(tmp_path),))
    assert str(tmp_path) in os.environ["PATH"].split(os.pathsep)


def test_ensure_path_skips_missing_dir(monkeypatch):
    """Olmayan dizin PATH'e EKLENMEMELI (kirletme)."""
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    ensure_path(extra=("/definitely/not/a/real/dir/xyz",))
    assert "/definitely/not/a/real/dir/xyz" not in os.environ["PATH"].split(os.pathsep)


def test_ensure_path_no_duplicate(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", f"/usr/bin{os.pathsep}{tmp_path}")
    ensure_path(extra=(str(tmp_path),))
    assert os.environ["PATH"].split(os.pathsep).count(str(tmp_path)) == 1
