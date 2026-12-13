"""运行配置：默认动作目录解析。"""

from __future__ import annotations

from pathlib import Path

from embodied.service import config
from embodied.service.config import Settings, default_movement_dir


def test_default_movement_dir_points_to_repo_movements(monkeypatch) -> None:
    monkeypatch.delenv("EMBODIED_MOVEMENTS_DIR", raising=False)
    repo_root = Path(__file__).resolve().parents[1]
    expected = repo_root / "movements"

    assert expected.is_dir()
    assert default_movement_dir() == expected
    assert Settings(_env_file=None).movement_dir == expected


def test_default_movement_dir_locates_nested_source_checkout(
    monkeypatch, tmp_path: Path
) -> None:
    checkout = (tmp_path / "checkout").resolve()
    (checkout / "movements").mkdir(parents=True)
    (checkout / "pyproject.toml").write_text(
        "[project]\nname = 'demo'\n", encoding="utf-8"
    )
    module_file = checkout / "src" / "embodied" / "service" / "config.py"
    module_file.parent.mkdir(parents=True)
    monkeypatch.setattr(config, "__file__", str(module_file))

    assert default_movement_dir() == checkout / "movements"


def test_default_movement_dir_ignores_host_project_markers(
    monkeypatch, tmp_path: Path
) -> None:
    """wheel 安装在宿主项目中时，不得采用宿主项目的 ``movements/``。"""
    host = (tmp_path / "host").resolve()
    (host / "movements").mkdir(parents=True)
    (host / "pyproject.toml").write_text("[project]\nname = 'host'\n", encoding="utf-8")
    module_file = (
        host
        / ".venv"
        / "lib"
        / "python3.12"
        / "site-packages"
        / "embodied"
        / "service"
        / "config.py"
    )
    module_file.parent.mkdir(parents=True)
    monkeypatch.setattr(config, "__file__", str(module_file))

    assert default_movement_dir() == module_file.parent / "movements"
    assert default_movement_dir() != host / "movements"


def test_settings_fall_back_to_trusted_path_in_shallow_layout(monkeypatch) -> None:
    """盘符根或 ``/`` 下一层的 checkout 曾因 ``parents[5]`` 越界而崩溃。"""
    monkeypatch.delenv("EMBODIED_MOVEMENTS_DIR", raising=False)
    monkeypatch.setattr(config, "__file__", "/E/src/embodied/service/config.py")

    movement_dir = default_movement_dir()
    settings = Settings(_env_file=None)

    assert movement_dir.is_absolute()
    assert movement_dir.name == "movements"
    assert movement_dir != Path.cwd() / "movements"
    assert settings.movement_dir == movement_dir


def test_settings_prefer_explicit_movement_dir(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("EMBODIED_MOVEMENTS_DIR", str(tmp_path))

    assert Settings(_env_file=None).movement_dir == tmp_path
