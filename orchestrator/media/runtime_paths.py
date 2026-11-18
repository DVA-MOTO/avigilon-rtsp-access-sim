from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path


class RuntimeBinaryNotFoundError(FileNotFoundError):
    """Raised when a required external media or broker binary cannot be located."""


@dataclass(frozen=True, slots=True)
class RuntimeEnvironment:
    """Resolved filesystem paths and subprocess environment for portable or dev execution."""

    app_root: Path
    bin_dir: Path
    data_dir: Path
    logs_dir: Path
    media_library_dir: Path
    normalized_cache_dir: Path
    web_dist_dir: Path
    mediamtx_exe: Path
    gst_launch_exe: Path
    gst_inspect_exe: Path
    ffmpeg_exe: Path
    ffprobe_exe: Path
    gst_plugin_path: Path | None

    def build_subprocess_env(self) -> dict[str, str]:
        """Return an environment dictionary with bundled runtime directories prepended to PATH."""
        env = os.environ.copy()
        path_entries: list[str] = [str(self.bin_dir)]

        gst_bin_dir = self.gst_launch_exe.parent
        if str(gst_bin_dir) not in path_entries:
            path_entries.append(str(gst_bin_dir))

        ffmpeg_bin_dir = self.ffmpeg_exe.parent
        if str(ffmpeg_bin_dir) not in path_entries:
            path_entries.append(str(ffmpeg_bin_dir))

        existing_path = env.get("PATH", "")
        env["PATH"] = ";".join(path_entries + ([existing_path] if existing_path else []))

        if self.gst_plugin_path is not None and self.gst_plugin_path.exists():
            env["GST_PLUGIN_PATH_1_0"] = str(self.gst_plugin_path)
            env["GST_PLUGIN_SYSTEM_PATH_1_0"] = str(self.gst_plugin_path)
            # Isolate plugin registry cache inside data_dir so service accounts have write access
            env["GST_REGISTRY_1_0"] = str(self.data_dir / "gstreamer-1.0-registry.bin")

        return env


def detect_app_root() -> Path:
    """Determine the root directory for both source checkouts and PyInstaller frozen bundles."""
    override = os.environ.get("AVIGILON_SIM_ROOT", "").strip()
    if override:
        return Path(override).resolve()

    if getattr(sys, "frozen", False):
        # PyInstaller one-dir or one-file places the executable in the portable root folder
        return Path(sys.executable).resolve().parent

    # Source tree: orchestrator/media/runtime_paths.py -> parents[2] is repository root
    return Path(__file__).resolve().parents[2]


def _resolve_executable(
    exe_name: str,
    candidate_dirs: list[Path],
    env_var_hints: list[str] | None = None,
) -> Path:
    """Locate an executable across bundled directories, environment hints, and system PATH."""
    for directory in candidate_dirs:
        candidate = directory / exe_name
        if candidate.is_file():
            return candidate.resolve()

    if env_var_hints:
        for var_name in env_var_hints:
            raw_val = os.environ.get(var_name, "").strip()
            if not raw_val:
                continue
            base = Path(raw_val)
            for sub in (base / exe_name, base / "bin" / exe_name, base / "1.0" / "msvc_x86_64" / "bin" / exe_name):
                if sub.is_file():
                    return sub.resolve()

    discovered = shutil.which(exe_name)
    if discovered:
        return Path(discovered).resolve()

    raise RuntimeBinaryNotFoundError(
        f"Required binary '{exe_name}' was not found in bundled runtime directories or system PATH."
    )


def resolve_runtime_environment(app_root: Path | None = None) -> RuntimeEnvironment:
    """Resolve and validate all runtime directories and external tool binaries."""
    root = (app_root or detect_app_root()).resolve()

    bin_dir = root / "bin"
    data_dir = root / "data"
    logs_dir = root / "logs"
    media_library_dir = root / "media_library"
    normalized_cache_dir = data_dir / "normalized_cache"

    for directory in (bin_dir, data_dir, logs_dir, media_library_dir, normalized_cache_dir):
        directory.mkdir(parents=True, exist_ok=True)

    # Support both compiled web-ui/dist (dev) and bundled web-ui (portable release)
    bundled_web = root / "web-ui"
    dev_web_dist = root / "web-ui" / "dist"
    web_dist_dir = dev_web_dist if dev_web_dist.is_dir() else bundled_web

    gst_candidates = [
        root / "runtime" / "gstreamer" / "bin",
        bin_dir,
        Path(r"C:\Program Files\gstreamer\1.0\msvc_x86_64\bin"),
        Path(r"C:\gstreamer\1.0\msvc_x86_64\bin"),
        Path.home() / "AppData" / "Local" / "Programs" / "gstreamer" / "1.0" / "msvc_x86_64" / "bin",
    ]
    ffmpeg_candidates = [
        root / "runtime" / "ffmpeg" / "bin",
        bin_dir,
    ]

    mediamtx_exe = _resolve_executable("mediamtx.exe", [bin_dir])
    gst_launch_exe = _resolve_executable(
        "gst-launch-1.0.exe",
        gst_candidates,
        env_var_hints=["GSTREAMER_1_0_ROOT_MSVC_X86_64", "GSTREAMER_ROOT"],
    )
    gst_inspect_exe = _resolve_executable(
        "gst-inspect-1.0.exe",
        [gst_launch_exe.parent, *gst_candidates],
        env_var_hints=["GSTREAMER_1_0_ROOT_MSVC_X86_64", "GSTREAMER_ROOT"],
    )
    ffmpeg_exe = _resolve_executable("ffmpeg.exe", ffmpeg_candidates)
    ffprobe_exe = _resolve_executable("ffprobe.exe", [ffmpeg_exe.parent, *ffmpeg_candidates])

    # Detect bundled or adjacent GStreamer plugin directory
    bundled_plugins = root / "runtime" / "gstreamer" / "lib" / "gstreamer-1.0"
    adjacent_plugins = gst_launch_exe.parent.parent / "lib" / "gstreamer-1.0"
    gst_plugin_path: Path | None = None
    if bundled_plugins.is_dir():
        gst_plugin_path = bundled_plugins.resolve()
    elif adjacent_plugins.is_dir():
        gst_plugin_path = adjacent_plugins.resolve()

    return RuntimeEnvironment(
        app_root=root,
        bin_dir=bin_dir,
        data_dir=data_dir,
        logs_dir=logs_dir,
        media_library_dir=media_library_dir,
        normalized_cache_dir=normalized_cache_dir,
        web_dist_dir=web_dist_dir,
        mediamtx_exe=mediamtx_exe,
        gst_launch_exe=gst_launch_exe,
        gst_inspect_exe=gst_inspect_exe,
        ffmpeg_exe=ffmpeg_exe,
        ffprobe_exe=ffprobe_exe,
        gst_plugin_path=gst_plugin_path,
    )
