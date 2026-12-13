"""运行配置：环境变量 / .env / CLI 覆盖（外部输入，属基础设施）。"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _find_source_movements_dir(module_file: Path) -> Path | None:
    """向上查找包含本模块源码与 ``movements/`` 的仓库根动作目录。"""
    for candidate in module_file.parents:
        movements = candidate / "movements"
        if (
            (candidate / "pyproject.toml").is_file()
            and movements.is_dir()
            and module_file.is_relative_to(candidate / "src")
        ):
            return movements
    return None


def default_movement_dir() -> Path:
    """默认动作目录：源码 checkout 中位于仓库根的 ``movements/``。

    从本模块位置逐级向上查找源码仓库根（要求本模块位于其 ``src/`` 下），不依赖
    固定祖先层级；找不到时（例如安装后的 wheel 不包含动作数据）回退到包目录内
    一个不会存在的路径，避免默认使用当前工作目录或宿主项目目录，因为它们中的
    Python 动作文件会被 ``importlib`` 执行。
    """
    module_file = Path(__file__).resolve()
    source_movements = _find_source_movements_dir(module_file)
    if source_movements is not None:
        return source_movements
    return module_file.parent / "movements"


DEFAULT_ALLOWED_SERVICES = [
    "ALTextToSpeech",
    "ALAnimatedSpeech",
    "ALRobotPosture",
    "ALMotion",
    "ALVideoDevice",
    "ALSpeechRecognition",
    "ALLeds",
    "ALAudioDevice",
    "ALMemory",
    "ALBehaviorManager",
    "ALTabletService",
]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        validate_by_name=True,
    )

    # 机器人类型与连接地址
    robot: Literal["nao", "pi"] = Field("nao", validation_alias="EMBODIED_ROBOT")
    nao_ip: str = Field("127.0.0.1", validation_alias="NAO_IP")
    nao_port: int = Field(9559, validation_alias="NAO_PORT")
    pi_ip: str = Field("192.168.149.1", validation_alias="EMBODIED_PI_IP")
    pi_rpc_port: int = Field(9030, validation_alias="EMBODIED_PI_RPC_PORT")
    pi_video_port: int = Field(8080, validation_alias="EMBODIED_PI_VIDEO_PORT")
    pi_timeout_s: float = Field(5.0, validation_alias="EMBODIED_PI_TIMEOUT_S")

    # 服务
    host: str = Field("0.0.0.0", validation_alias="EMBODIED_HOST")
    port: int = Field(19559, validation_alias="EMBODIED_PORT")
    mcp_path: str = Field("/mcp", validation_alias="EMBODIED_MCP_PATH")
    api_token: str | None = Field(None, validation_alias="EMBODIED_API_TOKEN")

    # 行为
    dry_run: bool = Field(False, validation_alias="EMBODIED_DRY_RUN")
    movement_dir: Path = Field(
        default_factory=default_movement_dir,
        validation_alias="EMBODIED_MOVEMENTS_DIR",
    )
    action_timeout_s: float = Field(30.0, validation_alias="EMBODIED_ACTION_TIMEOUT_S")
    asr_language: str = Field("Chinese", validation_alias="EMBODIED_ASR_LANGUAGE")
    camera_fps: int = Field(10, validation_alias="EMBODIED_CAMERA_FPS")
    camera_resolution: int = Field(1, validation_alias="EMBODIED_CAMERA_RESOLUTION")

    # 逃生舱
    enable_escape_hatch: bool = Field(
        False, validation_alias="EMBODIED_ENABLE_ESCAPE_HATCH"
    )
    allowed_services: list[str] = Field(
        default_factory=lambda: list(DEFAULT_ALLOWED_SERVICES),
        validation_alias="EMBODIED_ALLOWED_SERVICES",
    )

    log_level: str = Field("INFO", validation_alias="EMBODIED_LOG_LEVEL")
