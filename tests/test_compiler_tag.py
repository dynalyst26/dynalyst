"""One gfortran gets one label, whatever name finds it: conda calls it after its target
(arm64-apple-darwin20.0.0-gfortran), a notebook kernel may find it as plain gfortran."""
import json
import os
import sys

import pytest

from dynalyst import auto_env

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="shell-script stand-in compiler")


def _fake_compilers(tmp_path, monkeypatch, version="15.1.0"):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("gfortran", "arm64-apple-darwin20.0.0-gfortran", "x86_64-conda-linux-gnu-gfortran"):
        f = bin_dir / name
        f.write_text(f"#!/bin/sh\necho {version}\n")
        f.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("FC", raising=False)
    auto_env.compiler_tag.cache_clear()


def test_conda_and_plain_names_give_the_same_tag(tmp_path, monkeypatch):
    _fake_compilers(tmp_path, monkeypatch)
    tags = {auto_env.compiler_tag(n) for n in
            ("gfortran", "arm64-apple-darwin20.0.0-gfortran", "x86_64-conda-linux-gnu-gfortran")}
    assert tags == {"gfortran15"}
    auto_env.compiler_tag.cache_clear()


def _old_build(root, name, compiler):
    folder = root / "lib" / f"{auto_env.platform_tag()}-{name}"
    folder.mkdir(parents=True)
    (folder / "auto.o").write_bytes(b"\0")
    (folder / auto_env.BUILD_STAMP).write_text(json.dumps(
        {"host": auto_env.this_host(), "compiler": compiler, "folder": folder.name}))
    return folder


def test_a_build_named_after_condas_compiler_is_used_for_the_same_version(tmp_path, monkeypatch):
    _fake_compilers(tmp_path, monkeypatch)
    old = _old_build(tmp_path / "auto", "arm6415", "GNU Fortran (conda-forge gcc 15.1.0-2) 15.1.0")
    assert auto_env.find_lib_dir(tmp_path / "auto") == old
    auto_env.compiler_tag.cache_clear()


def test_a_build_of_another_version_is_still_refused(tmp_path, monkeypatch):
    _fake_compilers(tmp_path, monkeypatch)
    _old_build(tmp_path / "auto", "arm6414", "GNU Fortran (conda-forge gcc 14.2.0-1) 14.2.0")
    with pytest.raises(RuntimeError, match="another compiler"):
        auto_env.find_lib_dir(tmp_path / "auto")
    auto_env.compiler_tag.cache_clear()
