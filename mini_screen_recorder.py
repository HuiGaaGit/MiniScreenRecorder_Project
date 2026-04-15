from __future__ import annotations

import argparse
import contextlib
import ctypes
import io
import json
import os
import queue
import re
import struct
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

import numpy as np
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageGrab

BASE_DIR = Path(__file__).resolve().parent
AUDIO_VENDOR_DIR = BASE_DIR / "vendor_imports" / "mini_recorder_audio"
if AUDIO_VENDOR_DIR.exists():
    sys.path.insert(0, str(AUDIO_VENDOR_DIR))
FFMPEG_VENDOR_DIR = BASE_DIR / "vendor_imports" / "mini_recorder_ffmpeg"
if FFMPEG_VENDOR_DIR.exists():
    sys.path.insert(0, str(FFMPEG_VENDOR_DIR))

try:
    import pyaudiowpatch as audio_backend

    AUDIO_BACKEND_NAME = "PyAudioWPatch"
except Exception:
    try:
        import pyaudio as audio_backend

        AUDIO_BACKEND_NAME = "PyAudio"
    except Exception:
        audio_backend = None
        AUDIO_BACKEND_NAME = None

try:
    import imageio_ffmpeg
except Exception:
    imageio_ffmpeg = None

Rect = tuple[int, int, int, int]
DEFAULT_FPS = 12
DEFAULT_QUALITY = 88
DEFAULT_SCALE_LABEL = "100%"
DEFAULT_OUTPUT_RESOLUTION_KEY = "1600x900"
CUSTOM_OUTPUT_RESOLUTION_KEY = "custom"
DEFAULT_CUSTOM_OUTPUT_WIDTH = 1920
DEFAULT_CUSTOM_OUTPUT_HEIGHT = 1080
MIN_OUTPUT_DIMENSION = 2
MAX_OUTPUT_DIMENSION = 7680
MIN_QUALITY = 40
MAX_QUALITY = 95
MAX_FPS = 144
COMMON_FPS_PRESETS = (12, 24, 30, 60, 90, 120, 144)
AUDIO_SAMPLE_RATE = 48000
AUDIO_BUFFER_FRAMES = 2048
OUTPUT_RESOLUTION_PRESETS = {
    "1600x900": {"label": "1600 x 900", "size": (1600, 900)},
    "1920x1080": {"label": "1080P / FHD (1920 x 1080)", "size": (1920, 1080)},
    "2560x1440": {"label": "2K / QHD (2560 x 1440)", "size": (2560, 1440)},
    "3840x2160": {"label": "4K / UHD (3840 x 2160)", "size": (3840, 2160)},
    CUSTOM_OUTPUT_RESOLUTION_KEY: {"label": "Custom / 自定义", "size": None},
}

TRANSLATIONS = {
    "zh-CN": {
        "window_title": "迷你录屏器",
        "title": "迷你录屏器",
        "subtitle": "轻量桌面录屏，支持区域选择、可选音频和 MP4 输出。",
        "language": "语言",
        "output": "输出目录",
        "browse": "浏览",
        "region": "录制区域",
        "full_screen": "全屏",
        "select_area": "框选区域",
        "settings_group": "设置",
        "output_format": "输出格式",
        "output_resolution": "输出像素",
        "custom_output_size": "自定义宽高",
        "width": "宽",
        "height": "高",
        "max_output": "最高输出",
        "fps": "帧率",
        "quality": "画质",
        "output_scale": "输出缩放",
        "countdown": "倒计时",
        "audio": "音频",
        "system_audio": "系统声音",
        "microphone": "麦克风",
        "audio_off": "音频：关闭",
        "audio_on": "音频：{sources}",
        "status_ready": "就绪",
        "status_preparing": "正在准备录制...",
        "status_countdown": "{seconds} 秒后开始录制...",
        "status_recording": "录制中...",
        "status_recording_with_audio": "录制中，音频来源：{sources}",
        "status_progress": "录制中... 已采集 {frames} 帧",
        "status_encoding": "正在编码 MP4...",
        "status_saved": "已保存 {frames} 帧到 {format}。",
        "status_failed": "录制失败",
        "status_stopping": "正在停止并保存...",
        "start": "开始",
        "stop": "停止",
        "open_folder": "打开文件夹",
        "status_group": "状态",
        "latest_output": "最近输出",
        "no_recording_yet": "还没有录制文件",
        "audio_hint_ready": "音频模式默认关闭，需要时请自行勾选系统声音或麦克风。",
        "audio_hint_no_devices": "当前会话未检测到可用音频设备。",
        "audio_hint_partial": "检测到了音频设备，但默认系统声音或麦克风并不完整可用。",
        "audio_hint_backend_missing": "当前构建未包含音频采集依赖。",
        "audio_hint_error": "音频能力检查失败：{error}",
        "invalid_settings_title": "参数无效",
        "fps_range_error": "帧率必须在 1 到 {max_fps} 之间。",
        "quality_range_error": "画质必须在 {min_quality} 到 {max_quality} 之间。",
        "custom_resolution_range_error": "自定义宽高必须在 {min_value} 到 {max_value} 之间。",
        "open_folder_failed": "打开文件夹失败",
        "recording_failed": "录制失败",
        "audio_unavailable": "音频不可用",
        "system_audio_unavailable": "当前会话无法使用系统声音回采。",
        "microphone_unavailable": "当前会话无法使用默认麦克风。",
        "exit_title": "退出",
        "exit_message": "当前正在录制。是否停止并退出？",
        "select_area_tip": "拖动鼠标选择录制区域，按 Esc 取消。",
    },
    "en": {
        "window_title": "Mini Screen Recorder",
        "title": "Mini Screen Recorder",
        "subtitle": "Lightweight desktop capture with region selection, optional audio, and MP4 output.",
        "language": "Language",
        "output": "Output",
        "browse": "Browse",
        "region": "Region",
        "full_screen": "Full screen",
        "select_area": "Select area",
        "settings_group": "Settings",
        "output_format": "Output format",
        "output_resolution": "Resolution preset",
        "custom_output_size": "Custom size",
        "width": "Width",
        "height": "Height",
        "max_output": "Max output",
        "fps": "FPS",
        "quality": "Quality",
        "output_scale": "Output scale",
        "countdown": "Countdown",
        "audio": "Audio",
        "system_audio": "System audio",
        "microphone": "Microphone",
        "audio_off": "Audio: off",
        "audio_on": "Audio: {sources}",
        "status_ready": "Ready",
        "status_preparing": "Preparing to record...",
        "status_countdown": "Recording starts in {seconds}...",
        "status_recording": "Recording...",
        "status_recording_with_audio": "Recording with {sources}",
        "status_progress": "Recording... {frames} frames",
        "status_encoding": "Encoding MP4...",
        "status_saved": "Saved {frames} frames to {format}.",
        "status_failed": "Recording failed",
        "status_stopping": "Stopping and saving...",
        "start": "Start",
        "stop": "Stop",
        "open_folder": "Open folder",
        "status_group": "Status",
        "latest_output": "Latest output",
        "no_recording_yet": "No recording yet",
        "audio_hint_ready": "Audio mode is off by default. Enable system audio or microphone when needed.",
        "audio_hint_no_devices": "No audio devices detected in the current session.",
        "audio_hint_partial": "Audio devices were detected, but default system audio or microphone is incomplete.",
        "audio_hint_backend_missing": "Audio backend is not available in this build.",
        "audio_hint_error": "Audio check failed: {error}",
        "invalid_settings_title": "Invalid settings",
        "fps_range_error": "FPS must be between 1 and {max_fps}.",
        "quality_range_error": "Quality must be between {min_quality} and {max_quality}.",
        "custom_resolution_range_error": "Custom width and height must be between {min_value} and {max_value}.",
        "open_folder_failed": "Open folder failed",
        "recording_failed": "Recording failed",
        "audio_unavailable": "Audio unavailable",
        "system_audio_unavailable": "System audio loopback is unavailable in the current session.",
        "microphone_unavailable": "Microphone capture is unavailable in the current session.",
        "exit_title": "Exit",
        "exit_message": "A recording is in progress. Stop and exit?",
        "select_area_tip": "Drag to select a recording area. Press Esc to cancel.",
    },
}


def enable_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def get_virtual_screen_rect() -> Rect:
    user32 = ctypes.windll.user32
    left = user32.GetSystemMetrics(76)
    top = user32.GetSystemMetrics(77)
    width = user32.GetSystemMetrics(78)
    height = user32.GetSystemMetrics(79)
    return (left, top, left + width, top + height)


def rect_size(rect: Rect) -> tuple[int, int]:
    return rect[2] - rect[0], rect[3] - rect[1]


def format_region(rect: Rect | None) -> str:
    if rect is None:
        return "Full screen"
    width, height = rect_size(rect)
    return f"{width} x {height} @ ({rect[0]}, {rect[1]})"


def format_elapsed(seconds: float) -> str:
    total_seconds = max(0, int(seconds))
    hours, remainder = divmod(total_seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def detect_primary_display_metrics() -> tuple[int, int, int]:
    try:
        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32
        hdc = user32.GetDC(0)
        if not hdc:
            return 1920, 1080, 60
        try:
            width = int(gdi32.GetDeviceCaps(hdc, 8))
            height = int(gdi32.GetDeviceCaps(hdc, 10))
            refresh = int(gdi32.GetDeviceCaps(hdc, 116))
        finally:
            user32.ReleaseDC(0, hdc)
    except Exception:
        return 1920, 1080, 60
    if width <= 0 or height <= 0:
        width, height = 1920, 1080
    if refresh <= 1 or refresh > 1000:
        refresh = 60
    return width, height, refresh


def recommended_default_fps() -> int:
    width, height, refresh_rate = detect_primary_display_metrics()
    logical_processors = max(1, os.cpu_count() or 4)
    pixel_count = width * height
    display_cap = min(MAX_FPS, refresh_rate)
    if logical_processors < 4:
        hardware_cap = 24
    elif logical_processors < 8:
        hardware_cap = 60
    elif logical_processors < 12:
        hardware_cap = 90
    else:
        hardware_cap = 144
    if pixel_count >= 3840 * 2160:
        resolution_cap = 60
    elif pixel_count >= 2560 * 1440:
        resolution_cap = 90
    else:
        resolution_cap = 144
    target = min(display_cap, hardware_cap, resolution_cap)
    for fps in reversed(COMMON_FPS_PRESETS):
        if fps <= target:
            return fps
    return DEFAULT_FPS


def default_output_dir() -> Path:
    videos = Path.home() / "Videos"
    base = videos if videos.exists() else Path.cwd()
    return base / "MiniScreenRecorder"


def timestamped_output_path(directory: Path, output_format: str = "mp4") -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = output_format.lower().lstrip(".")
    return directory / f"recording_{stamp}.{suffix}"


def ensure_even(value: int) -> int:
    value = max(MIN_OUTPUT_DIMENSION, value)
    return value if value % 2 == 0 else value - 1


def output_resolution_labels() -> tuple[str, ...]:
    return tuple(preset["label"] for preset in OUTPUT_RESOLUTION_PRESETS.values())


def output_resolution_label(key: str) -> str:
    return str(OUTPUT_RESOLUTION_PRESETS[key]["label"])


def custom_output_resolution_size(width: int, height: int) -> tuple[int, int]:
    if (
        width < MIN_OUTPUT_DIMENSION
        or width > MAX_OUTPUT_DIMENSION
        or height < MIN_OUTPUT_DIMENSION
        or height > MAX_OUTPUT_DIMENSION
    ):
        raise ValueError(
            f"Custom width and height must be between {MIN_OUTPUT_DIMENSION} and {MAX_OUTPUT_DIMENSION}."
        )
    return ensure_even(width), ensure_even(height)


def output_resolution_size(
    key: str,
    custom_width: int = DEFAULT_CUSTOM_OUTPUT_WIDTH,
    custom_height: int = DEFAULT_CUSTOM_OUTPUT_HEIGHT,
) -> tuple[int, int]:
    if key == CUSTOM_OUTPUT_RESOLUTION_KEY:
        return custom_output_resolution_size(custom_width, custom_height)
    width, height = OUTPUT_RESOLUTION_PRESETS[key]["size"]
    return int(width), int(height)


def output_resolution_key_from_label(label: str) -> str:
    for key, preset in OUTPUT_RESOLUTION_PRESETS.items():
        if preset["label"] == label:
            return key
    raise KeyError(label)


def fit_output_size(width: int, height: int, max_output_size: tuple[int, int]) -> tuple[int, int]:
    max_width, max_height = max_output_size
    scale = min(1.0, max_width / width, max_height / height)
    width = int(round(width * scale))
    height = int(round(height * scale))
    return ensure_even(width), ensure_even(height)


def get_ffmpeg_exe() -> str:
    if imageio_ffmpeg is None:
        raise RuntimeError("MP4 encoder is unavailable because ffmpeg is not bundled in this build.")
    return imageio_ffmpeg.get_ffmpeg_exe()


def h264_crf_from_quality(quality: int) -> int:
    ratio = (quality - MIN_QUALITY) / (MAX_QUALITY - MIN_QUALITY)
    return int(round(32 - ratio * 16))


def transcode_to_mp4(source_path: Path, target_path: Path, quality: int, has_audio: bool) -> None:
    ffmpeg_exe = get_ffmpeg_exe()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg_exe,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(source_path),
        "-movflags",
        "+faststart",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        str(h264_crf_from_quality(quality)),
        "-pix_fmt",
        "yuv420p",
    ]
    if has_audio:
        command.extend(["-c:a", "aac", "-b:a", "192k"])
    else:
        command.append("-an")
    command.append(str(target_path))
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        stderr = (completed.stderr or "").strip()
        raise RuntimeError(f"MP4 transcode failed: {stderr or 'ffmpeg returned a non-zero exit code.'}")


def inspect_media(path: Path) -> dict[str, object]:
    if path.suffix.lower() == ".avi":
        return inspect_avi(path)

    ffmpeg_exe = get_ffmpeg_exe()
    completed = subprocess.run(
        [ffmpeg_exe, "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    info = completed.stderr or completed.stdout or ""
    size_match = re.search(r"(\d{2,5})x(\d{2,5})", info)
    fps_match = re.search(r"(\d+(?:\.\d+)?)\s+fps", info)
    duration_match = re.search(r"Duration:\s+(\d+):(\d+):(\d+(?:\.\d+)?)", info)
    width = int(size_match.group(1)) if size_match else 0
    height = int(size_match.group(2)) if size_match else 0
    fps = float(fps_match.group(1)) if fps_match else 0.0
    duration_seconds = 0.0
    if duration_match:
        hours = int(duration_match.group(1))
        minutes = int(duration_match.group(2))
        seconds = float(duration_match.group(3))
        duration_seconds = hours * 3600 + minutes * 60 + seconds
    return {
        "width": width,
        "height": height,
        "fps": fps,
        "duration_seconds": round(duration_seconds, 3),
        "file_size": path.stat().st_size,
        "container": path.suffix.lower().lstrip("."),
    }


@dataclass(slots=True)
class CaptureConfig:
    output_path: Path
    region: Rect
    fps: int
    quality: int
    scale: float
    max_output_size: tuple[int, int] = output_resolution_size(DEFAULT_OUTPUT_RESOLUTION_KEY)
    output_format: str = "mp4"
    audio: AudioCaptureConfig | None = None

    @property
    def output_size(self) -> tuple[int, int]:
        width, height = rect_size(self.region)
        scaled_width = max(2, int(round(width * self.scale)))
        scaled_height = max(2, int(round(height * self.scale)))
        return fit_output_size(scaled_width, scaled_height, self.max_output_size)


@dataclass(slots=True)
class AudioCaptureConfig:
    system_audio: bool = False
    microphone: bool = False
    sample_rate: int = AUDIO_SAMPLE_RATE
    channels: int = 2
    frames_per_buffer: int = AUDIO_BUFFER_FRAMES

    @property
    def enabled(self) -> bool:
        return self.system_audio or self.microphone


@dataclass(slots=True)
class CaptureResult:
    output_path: Path
    frames: int
    elapsed: float
    width: int
    height: int


class MJPEGAviWriter:
    def __init__(
        self,
        path: Path,
        width: int,
        height: int,
        fps: int,
        quality: int,
        audio_sample_rate: int | None = None,
        audio_channels: int = 2,
        audio_bits_per_sample: int = 16,
    ) -> None:
        self.path = path
        self.width = width
        self.height = height
        self.fps = fps
        self.quality = quality
        self.has_audio = audio_sample_rate is not None
        self.audio_sample_rate = audio_sample_rate or 0
        self.audio_channels = audio_channels
        self.audio_bits_per_sample = audio_bits_per_sample
        self.audio_block_align = max(1, audio_channels * audio_bits_per_sample // 8)
        self.audio_avg_bytes_per_sec = self.audio_sample_rate * self.audio_block_align
        self.frame_count = 0
        self.max_chunk_size = 0
        self.audio_bytes = 0
        self.max_audio_chunk_size = 0
        self.index: list[tuple[bytes, int, int, int]] = []
        self.lock = threading.Lock()
        self.file = path.open("w+b")
        self._write_headers()

    def _write_headers(self) -> None:
        f = self.file
        f.write(b"RIFF")
        self.riff_size_pos = f.tell()
        f.write(b"\x00\x00\x00\x00")
        f.write(b"AVI ")
        f.write(b"LIST")
        self.hdrl_size_pos = f.tell()
        f.write(b"\x00\x00\x00\x00")
        f.write(b"hdrl")
        f.write(b"avih")
        f.write(struct.pack("<I", 56))
        self.avih_pos = f.tell()
        f.write(b"\x00" * 56)
        f.write(b"LIST")
        self.strl_size_pos = f.tell()
        f.write(b"\x00\x00\x00\x00")
        f.write(b"strl")
        f.write(b"strh")
        f.write(struct.pack("<I", 56))
        self.strh_pos = f.tell()
        f.write(b"\x00" * 56)
        f.write(b"strf")
        f.write(struct.pack("<I", 40))
        self.strf_pos = f.tell()
        f.write(b"\x00" * 40)
        after_video_strl = f.tell()
        self._patch_list_size(self.strl_size_pos, after_video_strl)

        self.audio_strh_pos = None
        self.audio_strf_pos = None
        if self.has_audio:
            f.write(b"LIST")
            self.audio_strl_size_pos = f.tell()
            f.write(b"\x00\x00\x00\x00")
            f.write(b"strl")
            f.write(b"strh")
            f.write(struct.pack("<I", 56))
            self.audio_strh_pos = f.tell()
            f.write(b"\x00" * 56)
            f.write(b"strf")
            f.write(struct.pack("<I", 16))
            self.audio_strf_pos = f.tell()
            f.write(b"\x00" * 16)
            after_audio_strl = f.tell()
            self._patch_list_size(self.audio_strl_size_pos, after_audio_strl)

        self._patch_list_size(self.hdrl_size_pos, f.tell())
        self.movi_list_pos = f.tell()
        f.write(b"LIST")
        self.movi_size_pos = f.tell()
        f.write(b"\x00\x00\x00\x00")
        f.write(b"movi")
        self._rewrite_headers()

    def _patch_list_size(self, size_pos: int, end_pos: int) -> None:
        current = self.file.tell()
        self.file.seek(size_pos)
        self.file.write(struct.pack("<I", end_pos - size_pos - 4))
        self.file.seek(current)

    def _rewrite_headers(self) -> None:
        micro_sec_per_frame = int(round(1_000_000 / self.fps))
        max_bytes_per_sec = self.max_chunk_size * self.fps
        if self.has_audio:
            max_bytes_per_sec += self.audio_avg_bytes_per_sec
        suggested_buffer = max(self.max_chunk_size, self.max_audio_chunk_size, self.width * self.height)
        avih = struct.pack(
            "<IIIIIIIIII4I",
            micro_sec_per_frame,
            max_bytes_per_sec,
            0,
            0x10,
            self.frame_count,
            0,
            2 if self.has_audio else 1,
            suggested_buffer,
            self.width,
            self.height,
            0,
            0,
            0,
            0,
        )
        strh = struct.pack(
            "<4s4sIHHIIIIIIIIhhhh",
            b"vids",
            b"MJPG",
            0,
            0,
            0,
            0,
            1,
            self.fps,
            0,
            self.frame_count,
            suggested_buffer,
            0xFFFFFFFF,
            0,
            0,
            0,
            self.width,
            self.height,
        )
        strf = struct.pack(
            "<IIIHH4sIIIII",
            40,
            self.width,
            self.height,
            1,
            24,
            b"MJPG",
            self.width * self.height * 3,
            0,
            0,
            0,
            0,
        )
        current = self.file.tell()
        self.file.seek(self.avih_pos)
        self.file.write(avih)
        self.file.seek(self.strh_pos)
        self.file.write(strh)
        self.file.seek(self.strf_pos)
        self.file.write(strf)
        if self.has_audio and self.audio_strh_pos is not None and self.audio_strf_pos is not None:
            audio_samples = self.audio_bytes // self.audio_block_align
            audio_strh = struct.pack(
                "<4s4sIHHIIIIIIIIhhhh",
                b"auds",
                b"\x00\x00\x00\x00",
                0,
                0,
                0,
                0,
                self.audio_block_align,
                self.audio_avg_bytes_per_sec,
                0,
                audio_samples,
                self.max_audio_chunk_size,
                0xFFFFFFFF,
                self.audio_block_align,
                0,
                0,
                0,
                0,
            )
            audio_strf = struct.pack(
                "<HHIIHH",
                1,
                self.audio_channels,
                self.audio_sample_rate,
                self.audio_avg_bytes_per_sec,
                self.audio_block_align,
                self.audio_bits_per_sample,
            )
            self.file.seek(self.audio_strh_pos)
            self.file.write(audio_strh)
            self.file.seek(self.audio_strf_pos)
            self.file.write(audio_strf)
        self.file.seek(current)

    def add_frame(self, image: Image.Image) -> None:
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=self.quality, optimize=False)
        payload = buffer.getvalue()
        with self.lock:
            chunk_start = self.file.tell()
            self.file.write(b"00dc")
            self.file.write(struct.pack("<I", len(payload)))
            self.file.write(payload)
            if len(payload) % 2:
                self.file.write(b"\x00")
            self.frame_count += 1
            self.max_chunk_size = max(self.max_chunk_size, len(payload))
            offset = chunk_start - (self.movi_list_pos + 8)
            self.index.append((b"00dc", 0x10, offset, len(payload)))

    def add_audio_bytes(self, payload: bytes) -> None:
        if not self.has_audio or not payload:
            return
        with self.lock:
            chunk_start = self.file.tell()
            self.file.write(b"01wb")
            self.file.write(struct.pack("<I", len(payload)))
            self.file.write(payload)
            if len(payload) % 2:
                self.file.write(b"\x00")
            self.audio_bytes += len(payload)
            self.max_audio_chunk_size = max(self.max_audio_chunk_size, len(payload))
            offset = chunk_start - (self.movi_list_pos + 8)
            self.index.append((b"01wb", 0, offset, len(payload)))

    def close(self) -> None:
        with self.lock:
            if self.file.closed:
                return
            self._patch_list_size(self.movi_size_pos, self.file.tell())
            self.file.write(b"idx1")
            self.file.write(struct.pack("<I", len(self.index) * 16))
            for chunk_id, flags, offset, size in self.index:
                self.file.write(struct.pack("<4sIII", chunk_id, flags, offset, size))
            file_end = self.file.tell()
            self._rewrite_headers()
            self.file.seek(self.riff_size_pos)
            self.file.write(struct.pack("<I", file_end - 8))
            self.file.flush()
            self.file.close()


def capture_session(
    config: CaptureConfig,
    stop_event: threading.Event,
    notify: Callable[[str, dict[str, object]], None] | None = None,
    max_seconds: float | None = None,
) -> CaptureResult:
    width, height = config.output_size
    config.output_path.parent.mkdir(parents=True, exist_ok=True)
    output_format = config.output_format.lower()
    if output_format not in {"mp4", "avi"}:
        raise RuntimeError(f"Unsupported output format: {config.output_format}")
    temp_capture_path = (
        config.output_path.with_name(f"{config.output_path.stem}__capture_tmp.avi")
        if output_format == "mp4"
        else config.output_path
    )
    audio_config = config.audio if config.audio and config.audio.enabled else None
    writer = MJPEGAviWriter(
        temp_capture_path,
        width,
        height,
        config.fps,
        config.quality,
        audio_sample_rate=audio_config.sample_rate if audio_config else None,
        audio_channels=audio_config.channels if audio_config else 2,
    )
    audio_recorder: AudioRecorder | None = None

    def emit(event: str, **payload: object) -> None:
        if notify:
            notify(event, payload)

    frames = 0
    interval = 1.0 / config.fps
    start = time.perf_counter()
    next_tick = start
    last_report = -1.0

    try:
        if audio_config:
            audio_recorder = AudioRecorder(writer, audio_config, stop_event)
            sources = audio_recorder.open()
            audio_recorder.start()
        else:
            sources = []

        emit("started", output_path=str(config.output_path), width=width, height=height, audio_sources=sources)
        while not stop_event.is_set():
            now = time.perf_counter()
            if max_seconds is not None and now - start >= max_seconds:
                break
            if now < next_tick:
                time.sleep(min(next_tick - now, 0.01))
                continue

            frame = ImageGrab.grab(bbox=config.region, all_screens=True).convert("RGB")
            if config.scale != 1.0:
                frame = frame.resize((width, height), Image.Resampling.BILINEAR)
            writer.add_frame(frame)
            frames += 1

            elapsed = time.perf_counter() - start
            if last_report < 0 or elapsed - last_report >= 0.5:
                emit("progress", frames=frames, elapsed=elapsed)
                last_report = elapsed

            next_tick += interval
            if next_tick < time.perf_counter() - interval:
                next_tick = time.perf_counter()
    except Exception:
        stop_event.set()
        if audio_recorder is not None:
            audio_recorder.stop()
        writer.close()
        temp_capture_path.unlink(missing_ok=True)
        if frames == 0 and config.output_path.exists():
            config.output_path.unlink(missing_ok=True)
        raise

    stop_event.set()
    if audio_recorder is not None:
        audio_recorder.stop()
        audio_error = audio_recorder.error
        if audio_error is not None:
            writer.close()
            raise RuntimeError(f"Audio capture failed: {audio_error}") from audio_error

    writer.close()
    if output_format == "mp4":
        emit("progress", frames=frames, elapsed=time.perf_counter() - start)
        emit("encoding", output_path=str(config.output_path), width=width, height=height)
        try:
            transcode_to_mp4(temp_capture_path, config.output_path, config.quality, has_audio=audio_config is not None)
        except Exception:
            config.output_path.unlink(missing_ok=True)
            raise
        finally:
            temp_capture_path.unlink(missing_ok=True)

    elapsed = time.perf_counter() - start
    emit("finished", frames=frames, elapsed=elapsed, output_path=str(config.output_path), audio_sources=sources)
    return CaptureResult(config.output_path, frames, elapsed, width, height)


def inspect_avi(path: Path) -> dict[str, int]:
    with path.open("rb") as handle:
        header = handle.read(12)
        if header[:4] != b"RIFF" or header[8:12] != b"AVI ":
            raise ValueError("Not an AVI file")
        preview = handle.read(65536)
        file_size = path.stat().st_size
        tail = b""
        if file_size > 65536:
            handle.seek(max(12, file_size - 65536))
            tail = handle.read()
    avih_offset = preview.find(b"avih")
    idx1_offset = preview.find(b"idx1")
    if idx1_offset == -1 and tail:
        idx1_offset = tail.find(b"idx1")
    if avih_offset == -1:
        raise ValueError("avih chunk missing")
    size = struct.unpack_from("<I", preview, avih_offset + 4)[0]
    avih_data = preview[avih_offset + 8 : avih_offset + 8 + size]
    values = struct.unpack("<IIIIIIIIII4I", avih_data[:56])
    return {
        "microseconds_per_frame": values[0],
        "max_bytes_per_sec": values[1],
        "total_frames": values[4],
        "width": values[8],
        "height": values[9],
        "has_idx1": int(idx1_offset != -1),
        "file_size": file_size,
    }


def parse_region(text: str) -> Rect:
    numbers = [int(part.strip()) for part in text.split(",")]
    if len(numbers) != 4:
        raise ValueError("Region must be left,top,right,bottom")
    left, top, right, bottom = numbers
    if right <= left or bottom <= top:
        raise ValueError("Region must have positive width and height")
    return (left, top, right, bottom)


def scale_from_label(label: str) -> float:
    mapping = {"100%": 1.0, "75%": 0.75, "50%": 0.5}
    return mapping[label]


def probe_audio_capabilities() -> dict[str, object]:
    if audio_backend is None:
        return {
            "backend": AUDIO_BACKEND_NAME,
            "system_audio": False,
            "microphone": False,
            "supported": False,
            "status": "backend_missing",
            "error": "",
        }

    pa = None
    try:
        pa = audio_backend.PyAudio()
        device_count = pa.get_device_count()
        system_audio = False
        microphone = False
        if device_count > 0:
            with contextlib.suppress(Exception):
                pa.get_default_wasapi_loopback()
                system_audio = True
            with contextlib.suppress(Exception):
                pa.get_default_input_device_info()
                microphone = True

        supported = system_audio or microphone
        if supported:
            status = "ready"
        elif device_count == 0:
            status = "no_devices"
        else:
            status = "partial"

        return {
            "backend": AUDIO_BACKEND_NAME,
            "system_audio": system_audio,
            "microphone": microphone,
            "supported": supported,
            "status": status,
            "error": "",
        }
    except Exception as exc:
        return {
            "backend": AUDIO_BACKEND_NAME,
            "system_audio": False,
            "microphone": False,
            "supported": False,
            "status": "error",
            "error": str(exc),
        }
    finally:
        if pa is not None:
            with contextlib.suppress(Exception):
                pa.terminate()


class AudioRecorder:
    def __init__(self, writer: MJPEGAviWriter, config: AudioCaptureConfig, stop_event: threading.Event) -> None:
        self.writer = writer
        self.config = config
        self.stop_event = stop_event
        self.pa = None
        self.system_stream = None
        self.microphone_stream = None
        self.system_channels = 0
        self.microphone_channels = 0
        self.thread: threading.Thread | None = None
        self.error: Exception | None = None
        self.sources: list[str] = []

    def open(self) -> list[str]:
        if audio_backend is None:
            raise RuntimeError("Audio backend is not available in this build.")

        self.pa = audio_backend.PyAudio()
        if self.config.system_audio:
            try:
                info = self.pa.get_default_wasapi_loopback()
            except Exception as exc:
                raise RuntimeError(f"System audio is unavailable: {exc}") from exc
            self.system_channels = self._resolve_channels(info)
            self.system_stream = self.pa.open(
                format=audio_backend.paInt16,
                channels=self.system_channels,
                rate=self.config.sample_rate,
                input=True,
                frames_per_buffer=self.config.frames_per_buffer,
                input_device_index=info["index"],
            )
            self.sources.append("system audio")

        if self.config.microphone:
            try:
                info = self.pa.get_default_input_device_info()
            except Exception as exc:
                raise RuntimeError(f"Microphone is unavailable: {exc}") from exc
            self.microphone_channels = self._resolve_channels(info)
            self.microphone_stream = self.pa.open(
                format=audio_backend.paInt16,
                channels=self.microphone_channels,
                rate=self.config.sample_rate,
                input=True,
                frames_per_buffer=self.config.frames_per_buffer,
                input_device_index=info["index"],
            )
            self.sources.append("microphone")

        if not self.sources:
            raise RuntimeError("Audio recorder was created without any enabled source.")
        return self.sources

    def start(self) -> None:
        self.thread = threading.Thread(target=self._run, name="mini-screen-audio", daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        self.close()
        self.join()

    def join(self) -> None:
        if self.thread is not None:
            self.thread.join(timeout=3.0)

    def close(self) -> None:
        for stream in (self.system_stream, self.microphone_stream):
            if stream is not None:
                with contextlib.suppress(Exception):
                    stream.stop_stream()
                with contextlib.suppress(Exception):
                    stream.close()
        self.system_stream = None
        self.microphone_stream = None
        if self.pa is not None:
            with contextlib.suppress(Exception):
                self.pa.terminate()
            self.pa = None

    def _run(self) -> None:
        try:
            while not self.stop_event.is_set():
                chunks: list[np.ndarray] = []
                if self.system_stream is not None:
                    data = self.system_stream.read(self.config.frames_per_buffer, exception_on_overflow=False)
                    chunks.append(self._normalize_chunk(data, self.system_channels))
                if self.microphone_stream is not None:
                    data = self.microphone_stream.read(self.config.frames_per_buffer, exception_on_overflow=False)
                    chunks.append(self._normalize_chunk(data, self.microphone_channels))
                if not chunks:
                    continue
                mixed = self._mix_chunks(chunks)
                self.writer.add_audio_bytes(mixed.tobytes())
        except Exception as exc:
            self.error = exc
            self.stop_event.set()

    def _resolve_channels(self, info: dict[str, object]) -> int:
        max_input = int(info.get("maxInputChannels", 0))
        if max_input <= 0:
            raise RuntimeError(f"Device '{info.get('name', 'unknown')}' has no input channels.")
        return min(2, max_input)

    def _normalize_chunk(self, payload: bytes, channels: int) -> np.ndarray:
        samples = np.frombuffer(payload, dtype=np.int16)
        if channels <= 0:
            raise RuntimeError("Invalid audio channel configuration.")
        frames = samples.size // channels
        samples = samples[: frames * channels].reshape(frames, channels)
        if channels == 1:
            samples = np.repeat(samples, 2, axis=1)
        elif channels > 2:
            samples = samples[:, :2]
        return samples

    def _mix_chunks(self, chunks: list[np.ndarray]) -> np.ndarray:
        if len(chunks) == 1:
            return chunks[0]
        frame_count = min(chunk.shape[0] for chunk in chunks)
        mix = np.zeros((frame_count, 2), dtype=np.int32)
        for chunk in chunks:
            mix += chunk[:frame_count].astype(np.int32)
        mix //= len(chunks)
        np.clip(mix, -32768, 32767, out=mix)
        return mix.astype(np.int16)


class RegionSelector:
    def __init__(self, parent: tk.Tk, prompt_text: str, initial_rect: Rect | None = None) -> None:
        self.parent = parent
        self.prompt_text = prompt_text
        self.initial_rect = initial_rect
        self.result: Rect | None = None
        self.overlay: tk.Toplevel | None = None
        self.canvas: tk.Canvas | None = None
        self.selection_id: int | None = None
        self.start_x = 0
        self.start_y = 0
        self.screen_rect = get_virtual_screen_rect()

    def pick(self) -> Rect | None:
        left, top, right, bottom = self.screen_rect
        width, height = right - left, bottom - top
        self.overlay = tk.Toplevel(self.parent)
        self.overlay.overrideredirect(True)
        self.overlay.attributes("-topmost", True)
        self.overlay.attributes("-alpha", 0.25)
        self.overlay.configure(bg="black")
        self.overlay.geometry(f"{width}x{height}{left:+d}{top:+d}")
        self.overlay.focus_force()

        self.canvas = tk.Canvas(self.overlay, highlightthickness=0, cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.create_text(
            24,
            24,
            anchor="nw",
            fill="white",
            text=self.prompt_text,
            font=("Segoe UI", 12, "bold"),
        )
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.overlay.bind("<Escape>", lambda _event: self._finish(None))
        self.parent.wait_window(self.overlay)
        return self.result

    def _on_press(self, event: tk.Event[tk.Canvas]) -> None:
        self.start_x = event.x
        self.start_y = event.y
        if self.selection_id is not None and self.canvas is not None:
            self.canvas.delete(self.selection_id)
        if self.canvas is not None:
            self.selection_id = self.canvas.create_rectangle(
                event.x,
                event.y,
                event.x,
                event.y,
                outline="#ff4d4f",
                width=2,
            )

    def _on_drag(self, event: tk.Event[tk.Canvas]) -> None:
        if self.canvas is not None and self.selection_id is not None:
            self.canvas.coords(self.selection_id, self.start_x, self.start_y, event.x, event.y)

    def _on_release(self, event: tk.Event[tk.Canvas]) -> None:
        if self.canvas is None:
            self._finish(None)
            return
        x1, y1 = self.start_x, self.start_y
        x2, y2 = event.x, event.y
        left, top = self.screen_rect[0], self.screen_rect[1]
        region = (
            min(x1, x2) + left,
            min(y1, y2) + top,
            max(x1, x2) + left,
            max(y1, y2) + top,
        )
        width, height = rect_size(region)
        self._finish(region if width >= 16 and height >= 16 else None)

    def _finish(self, result: Rect | None) -> None:
        self.result = result
        if self.overlay is not None:
            self.overlay.destroy()


class RecorderApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Mini Screen Recorder")
        self.root.geometry("540x380")
        self.root.resizable(True, True)

        self.capture_region: Rect | None = None
        self.last_output: Path | None = None
        self.recording_thread: threading.Thread | None = None
        self.stop_event = threading.Event()
        self.events: queue.Queue[tuple[str, dict[str, object]]] = queue.Queue()
        self.recording = False

        self.language_var = tk.StringVar(value="zh-CN")
        self.language_display_var = tk.StringVar(value="中文")
        self.output_dir_var = tk.StringVar(value=str(default_output_dir()))
        self.region_var = tk.StringVar(value="")
        self.status_var = tk.StringVar(value="")
        self.elapsed_var = tk.StringVar(value="00:00")
        self.file_var = tk.StringVar(value="")
        self.audio_mode_var = tk.StringVar(value="")
        self.output_format_var = tk.StringVar(value="MP4")
        self.output_resolution_var = tk.StringVar(value=output_resolution_label(DEFAULT_OUTPUT_RESOLUTION_KEY))
        self.custom_width_var = tk.IntVar(value=DEFAULT_CUSTOM_OUTPUT_WIDTH)
        self.custom_height_var = tk.IntVar(value=DEFAULT_CUSTOM_OUTPUT_HEIGHT)
        self.fps_var = tk.StringVar(value=str(recommended_default_fps()))
        self.quality_var = tk.IntVar(value=DEFAULT_QUALITY)
        self.countdown_var = tk.IntVar(value=3)
        self.scale_var = tk.StringVar(value=DEFAULT_SCALE_LABEL)
        self.system_audio_var = tk.BooleanVar(value=False)
        self.microphone_var = tk.BooleanVar(value=False)
        self.audio_caps = probe_audio_capabilities()
        self.audio_hint_var = tk.StringVar(value="")
        self.status_state: tuple[str, dict[str, object]] = ("status_ready", {})
        self.audio_mode_state: tuple[str, dict[str, object]] = ("audio_off", {})

        self._build_ui()
        self._fit_window_to_content()
        self._poll_events()
        self.root.bind("<Configure>", self._on_root_resize)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _t(self, key: str, **kwargs: object) -> str:
        template = TRANSLATIONS[self.language_var.get()][key]
        return template.format(**kwargs)

    def _language_display(self, code: str) -> str:
        return "中文" if code == "zh-CN" else "English"

    def _language_code_from_display(self, label: str) -> str:
        return "zh-CN" if label == "中文" else "en"

    def _format_audio_sources(self, sources: list[str]) -> str:
        mapping = {
            "system audio": self._t("system_audio"),
            "microphone": self._t("microphone"),
        }
        return " + ".join(mapping.get(source, source) for source in sources)

    def _render_text(self, key: str, kwargs: dict[str, object]) -> str:
        rendered = dict(kwargs)
        if "sources" in rendered and isinstance(rendered["sources"], list):
            rendered["sources"] = self._format_audio_sources(rendered["sources"])
        return self._t(key, **rendered)

    def _set_status(self, key: str, **kwargs: object) -> None:
        state = dict(kwargs)
        self.status_state = (key, state)
        self.status_var.set(self._render_text(key, state))

    def _set_audio_mode(self, key: str, **kwargs: object) -> None:
        state = dict(kwargs)
        self.audio_mode_state = (key, state)
        self.audio_mode_var.set(self._render_text(key, state))

    def _format_region_text(self, rect: Rect | None) -> str:
        if rect is None:
            return self._t("full_screen")
        width, height = rect_size(rect)
        return f"{width} x {height} @ ({rect[0]}, {rect[1]})"

    def _current_audio_hint(self) -> str:
        status = str(self.audio_caps.get("status", "ready"))
        if status == "error":
            return self._t("audio_hint_error", error=self.audio_caps.get("error", ""))
        return self._t(f"audio_hint_{status}")

    def _sync_text_state(self) -> None:
        self.root.title(self._t("window_title"))
        self.language_display_var.set(self._language_display(self.language_var.get()))
        self.region_var.set(self._format_region_text(self.capture_region))
        self.audio_hint_var.set(self._current_audio_hint())
        key, kwargs = self.status_state
        self.status_var.set(self._render_text(key, kwargs))
        key, kwargs = self.audio_mode_state
        self.audio_mode_var.set(self._render_text(key, kwargs))
        if self.last_output is None:
            self.file_var.set(self._t("no_recording_yet"))
        else:
            self.file_var.set(str(self.last_output))
        if hasattr(self, "start_button"):
            self.start_button.config(state="disabled" if self.recording else "normal")
        if hasattr(self, "stop_button"):
            self.stop_button.config(state="normal" if self.recording else "disabled")

    def _rebuild_ui(self) -> None:
        for child in self.root.winfo_children():
            child.destroy()
        self._build_ui()
        self._fit_window_to_content()

    def _on_language_selected(self, _event: tk.Event[tk.Widget] | None = None) -> None:
        selected = self._language_code_from_display(self.language_display_var.get())
        if selected == self.language_var.get():
            return
        self.language_var.set(selected)
        self._rebuild_ui()

    def _on_output_resolution_selected(self, _event: tk.Event[tk.Widget] | None = None) -> None:
        self._sync_output_resolution_controls()

    def _sync_output_resolution_controls(self) -> None:
        if not hasattr(self, "custom_width_spin"):
            return
        try:
            resolution_key = output_resolution_key_from_label(self.output_resolution_var.get())
        except KeyError:
            resolution_key = DEFAULT_OUTPUT_RESOLUTION_KEY
        state = "normal" if resolution_key == CUSTOM_OUTPUT_RESOLUTION_KEY else "disabled"
        self.custom_width_spin.config(state=state)
        self.custom_height_spin.config(state=state)

    def _build_ui(self) -> None:
        container = ttk.Frame(self.root, padding=14)
        container.pack(fill="both", expand=True)

        title = ttk.Label(container, text=self._t("title"), font=("Segoe UI", 15, "bold"))
        title.pack(anchor="w")
        ttk.Label(container, text=self._t("subtitle"), foreground="#555555").pack(anchor="w", pady=(2, 12))

        output_row = ttk.Frame(container)
        output_row.pack(fill="x")
        ttk.Label(output_row, text=self._t("output")).pack(side="left")
        ttk.Entry(output_row, textvariable=self.output_dir_var).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(output_row, text=self._t("browse"), command=self._choose_output_dir).pack(side="left")

        region_row = ttk.Frame(container)
        region_row.pack(fill="x", pady=(12, 0))
        ttk.Label(region_row, text=self._t("region")).pack(side="left")
        ttk.Label(region_row, textvariable=self.region_var).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(region_row, text=self._t("full_screen"), command=self._use_full_screen).pack(side="left", padx=(0, 6))
        ttk.Button(region_row, text=self._t("select_area"), command=self._select_area).pack(side="left")

        settings = ttk.LabelFrame(container, text=self._t("settings_group"), padding=(12, 10))
        settings.pack(fill="x", pady=(12, 0))

        ttk.Label(settings, text=self._t("language")).grid(row=0, column=0, sticky="w")
        self.language_combo = ttk.Combobox(
            settings,
            values=("中文", "English"),
            width=10,
            textvariable=self.language_display_var,
            state="readonly",
        )
        self.language_combo.grid(row=0, column=1, sticky="w", padx=(8, 18))
        self.language_combo.bind("<<ComboboxSelected>>", self._on_language_selected)

        ttk.Label(settings, text=self._t("output_format")).grid(row=0, column=2, sticky="w")
        self.output_format_combo = ttk.Combobox(
            settings,
            values=("MP4", "AVI"),
            width=8,
            textvariable=self.output_format_var,
            state="readonly",
        )
        self.output_format_combo.grid(row=0, column=3, sticky="w", padx=(8, 18))

        ttk.Label(settings, text=self._t("fps")).grid(row=1, column=0, sticky="w", pady=(10, 0))
        ttk.Spinbox(settings, from_=1, to=MAX_FPS, increment=1, width=8, textvariable=self.fps_var).grid(
            row=1, column=1, sticky="w", padx=(8, 18), pady=(10, 0)
        )
        ttk.Label(settings, text=self._t("quality")).grid(row=1, column=2, sticky="w", pady=(10, 0))
        ttk.Spinbox(settings, from_=MIN_QUALITY, to=MAX_QUALITY, width=6, textvariable=self.quality_var).grid(
            row=1, column=3, sticky="w", padx=(8, 18), pady=(10, 0)
        )

        ttk.Label(settings, text=self._t("output_scale")).grid(row=2, column=0, sticky="w", pady=(10, 0))
        ttk.Combobox(
            settings,
            values=("100%", "75%", "50%"),
            width=7,
            textvariable=self.scale_var,
            state="readonly",
        ).grid(row=2, column=1, sticky="w", padx=(8, 18), pady=(10, 0))
        ttk.Label(settings, text=self._t("countdown")).grid(row=2, column=2, sticky="w", pady=(10, 0))
        ttk.Spinbox(settings, from_=0, to=5, width=6, textvariable=self.countdown_var).grid(
            row=2, column=3, sticky="w", padx=(8, 18), pady=(10, 0)
        )

        ttk.Label(settings, text=self._t("output_resolution")).grid(row=3, column=0, sticky="w", pady=(10, 0))
        self.output_resolution_combo = ttk.Combobox(
            settings,
            values=output_resolution_labels(),
            width=28,
            textvariable=self.output_resolution_var,
            state="readonly",
        )
        self.output_resolution_combo.grid(row=3, column=1, sticky="w", padx=(8, 18), pady=(10, 0))
        self.output_resolution_combo.bind("<<ComboboxSelected>>", self._on_output_resolution_selected)

        custom_row = ttk.Frame(settings)
        custom_row.grid(row=4, column=0, columnspan=4, sticky="w", pady=(10, 0))
        ttk.Label(custom_row, text=self._t("custom_output_size")).pack(side="left")
        ttk.Label(custom_row, text=self._t("width")).pack(side="left", padx=(12, 4))
        self.custom_width_spin = ttk.Spinbox(
            custom_row,
            from_=MIN_OUTPUT_DIMENSION,
            to=MAX_OUTPUT_DIMENSION,
            width=8,
            textvariable=self.custom_width_var,
        )
        self.custom_width_spin.pack(side="left")
        ttk.Label(custom_row, text="x").pack(side="left", padx=6)
        ttk.Label(custom_row, text=self._t("height")).pack(side="left", padx=(0, 4))
        self.custom_height_spin = ttk.Spinbox(
            custom_row,
            from_=MIN_OUTPUT_DIMENSION,
            to=MAX_OUTPUT_DIMENSION,
            width=8,
            textvariable=self.custom_height_var,
        )
        self.custom_height_spin.pack(side="left")

        audio_row = ttk.Frame(settings)
        audio_row.grid(row=5, column=0, columnspan=4, sticky="w", pady=(12, 0))
        ttk.Label(audio_row, text=self._t("audio")).pack(side="left")
        self.system_audio_check = ttk.Checkbutton(audio_row, text=self._t("system_audio"), variable=self.system_audio_var)
        self.system_audio_check.pack(side="left", padx=(12, 0))
        self.microphone_check = ttk.Checkbutton(audio_row, text=self._t("microphone"), variable=self.microphone_var)
        self.microphone_check.pack(side="left", padx=(12, 0))
        if not bool(self.audio_caps["system_audio"]):
            self.system_audio_check.config(state="disabled")
        if not bool(self.audio_caps["microphone"]):
            self.microphone_check.config(state="disabled")

        ttk.Label(container, textvariable=self.audio_hint_var, foreground="#666666", wraplength=500).pack(
            anchor="w", pady=(4, 0)
        )

        actions = ttk.Frame(container)
        actions.pack(fill="x", pady=(16, 0))
        self.start_button = ttk.Button(actions, text=self._t("start"), command=self._start_recording)
        self.start_button.pack(side="left")
        self.stop_button = ttk.Button(actions, text=self._t("stop"), command=self._stop_recording, state="disabled")
        self.stop_button.pack(side="left", padx=8)
        ttk.Button(actions, text=self._t("open_folder"), command=self._open_output_folder).pack(side="left")
        self.status_frame = ttk.LabelFrame(container, text=self._t("status_group"), padding=(12, 10))
        self.status_frame.pack(fill="both", expand=True, pady=(14, 0))

        status_header = ttk.Frame(self.status_frame)
        status_header.pack(fill="x")
        ttk.Label(status_header, textvariable=self.status_var, foreground="#1f4e79").pack(side="left", anchor="w")
        ttk.Label(status_header, textvariable=self.elapsed_var, font=("Consolas", 12, "bold")).pack(side="right")

        ttk.Separator(self.status_frame, orient="horizontal").pack(fill="x", pady=8)
        ttk.Label(self.status_frame, textvariable=self.audio_mode_var, foreground="#666666").pack(anchor="w")
        ttk.Label(self.status_frame, text=self._t("latest_output"), foreground="#666666").pack(anchor="w")
        self.file_label = ttk.Label(
            self.status_frame,
            textvariable=self.file_var,
            wraplength=460,
            justify="left",
            foreground="#555555",
        )
        self.file_label.pack(fill="x", anchor="w", pady=(4, 0))
        self._sync_output_resolution_controls()
        self._sync_text_state()

    def _fit_window_to_content(self) -> None:
        self.root.update_idletasks()
        width = max(640, self.root.winfo_reqwidth() + 16)
        height = max(520, self.root.winfo_reqheight() + 16)
        self.root.geometry(f"{width}x{height}")
        self.root.minsize(width, height)

    def _on_root_resize(self, event: tk.Event[tk.Tk]) -> None:
        if event.widget is not self.root:
            return
        wrap = max(320, event.width - 80)
        if hasattr(self, "file_label"):
            self.file_label.configure(wraplength=wrap)

    def _describe_audio_mode(self, audio_config: AudioCaptureConfig | None) -> str:
        if audio_config is None or not audio_config.enabled:
            return self._t("audio_off")
        parts: list[str] = []
        if audio_config.system_audio:
            parts.append(self._t("system_audio"))
        if audio_config.microphone:
            parts.append(self._t("microphone"))
        return self._t("audio_on", sources=" + ".join(parts))

    def _choose_output_dir(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.output_dir_var.get() or str(Path.cwd()))
        if chosen:
            self.output_dir_var.set(chosen)

    def _use_full_screen(self) -> None:
        self.capture_region = None
        self.region_var.set(self._format_region_text(self.capture_region))

    def _select_area(self) -> None:
        self.root.withdraw()
        self.root.update_idletasks()
        selector = RegionSelector(self.root, self._t("select_area_tip"), self.capture_region)
        result = selector.pick()
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        if result is not None:
            self.capture_region = result
            self.region_var.set(self._format_region_text(result))

    def _start_recording(self) -> None:
        if self.recording:
            return
        try:
            fps = int(self.fps_var.get())
            quality = int(self.quality_var.get())
            countdown = int(self.countdown_var.get())
            scale = scale_from_label(self.scale_var.get())
            resolution_key = output_resolution_key_from_label(self.output_resolution_var.get())
            custom_width = int(self.custom_width_var.get())
            custom_height = int(self.custom_height_var.get())
        except Exception as exc:
            messagebox.showerror(self._t("invalid_settings_title"), str(exc))
            return
        if fps < 1 or fps > MAX_FPS:
            messagebox.showerror(self._t("invalid_settings_title"), self._t("fps_range_error", max_fps=MAX_FPS))
            return
        if quality < MIN_QUALITY or quality > MAX_QUALITY:
            messagebox.showerror(
                self._t("invalid_settings_title"),
                self._t("quality_range_error", min_quality=MIN_QUALITY, max_quality=MAX_QUALITY),
            )
            return
        if resolution_key == CUSTOM_OUTPUT_RESOLUTION_KEY and (
            custom_width < MIN_OUTPUT_DIMENSION
            or custom_width > MAX_OUTPUT_DIMENSION
            or custom_height < MIN_OUTPUT_DIMENSION
            or custom_height > MAX_OUTPUT_DIMENSION
        ):
            messagebox.showerror(
                self._t("invalid_settings_title"),
                self._t(
                    "custom_resolution_range_error",
                    min_value=MIN_OUTPUT_DIMENSION,
                    max_value=MAX_OUTPUT_DIMENSION,
                ),
            )
            return
        try:
            max_output_size = output_resolution_size(resolution_key, custom_width, custom_height)
        except ValueError as exc:
            messagebox.showerror(self._t("invalid_settings_title"), str(exc))
            return

        audio_config = AudioCaptureConfig(
            system_audio=self.system_audio_var.get(),
            microphone=self.microphone_var.get(),
        )
        if audio_config.system_audio and not bool(self.audio_caps["system_audio"]):
            messagebox.showerror(self._t("audio_unavailable"), self._t("system_audio_unavailable"))
            return
        if audio_config.microphone and not bool(self.audio_caps["microphone"]):
            messagebox.showerror(self._t("audio_unavailable"), self._t("microphone_unavailable"))
            return
        if not audio_config.enabled:
            audio_config = None

        output_format = self.output_format_var.get().lower()
        output_dir = Path(self.output_dir_var.get()).expanduser()
        output_path = timestamped_output_path(output_dir, output_format)
        region = self.capture_region or get_virtual_screen_rect()
        config = CaptureConfig(
            output_path=output_path,
            region=region,
            fps=fps,
            quality=quality,
            scale=scale,
            max_output_size=max_output_size,
            output_format=output_format,
            audio=audio_config,
        )

        self.start_button.config(state="disabled")
        self.stop_button.config(state="normal")
        self.last_output = output_path
        self._set_status("status_preparing")
        self.file_var.set(str(output_path))
        self.elapsed_var.set("00:00")
        if audio_config is None:
            self._set_audio_mode("audio_off")
        else:
            sources: list[str] = []
            if audio_config.system_audio:
                sources.append("system audio")
            if audio_config.microphone:
                sources.append("microphone")
            self._set_audio_mode("audio_on", sources=sources)
        self._countdown_then_record(config, countdown)

    def _countdown_then_record(self, config: CaptureConfig, remaining: int) -> None:
        if remaining > 0:
            self._set_status("status_countdown", seconds=remaining)
            self.root.after(1000, lambda: self._countdown_then_record(config, remaining - 1))
            return
        self.root.iconify()
        self.root.after(250, lambda: self._launch_recording(config))

    def _launch_recording(self, config: CaptureConfig) -> None:
        self.stop_event.clear()
        self.recording = True
        self.last_output = config.output_path

        def worker() -> None:
            try:
                capture_session(config, self.stop_event, self._enqueue_event)
            except Exception as exc:
                self._enqueue_event("error", {"message": str(exc)})

        self.recording_thread = threading.Thread(target=worker, name="mini-screen-recorder", daemon=True)
        self.recording_thread.start()

    def _stop_recording(self) -> None:
        if not self.recording:
            return
        self._set_status("status_stopping")
        self.stop_event.set()
        self.stop_button.config(state="disabled")

    def _open_output_folder(self) -> None:
        target = Path(self.output_dir_var.get()).expanduser()
        target.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(target)
        except Exception as exc:
            messagebox.showerror(self._t("open_folder_failed"), str(exc))

    def _enqueue_event(self, event: str, payload: dict[str, object]) -> None:
        self.events.put((event, payload))

    def _poll_events(self) -> None:
        try:
            while True:
                event, payload = self.events.get_nowait()
                self._handle_event(event, payload)
        except queue.Empty:
            pass
        self.root.after(150, self._poll_events)

    def _handle_event(self, event: str, payload: dict[str, object]) -> None:
        if event == "started":
            sources = payload.get("audio_sources", [])
            if isinstance(sources, list) and sources:
                self._set_status("status_recording_with_audio", sources=sources)
                self._set_audio_mode("audio_on", sources=sources)
            else:
                self._set_status("status_recording")
                self._set_audio_mode("audio_off")
            return
        if event == "progress":
            elapsed = float(payload.get("elapsed", 0.0))
            frames = int(payload.get("frames", 0))
            self._set_status("status_progress", frames=frames)
            self.elapsed_var.set(format_elapsed(elapsed))
            return
        if event == "encoding":
            self._set_status("status_encoding")
            return
        if event == "finished":
            self.recording = False
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
            self.start_button.config(state="normal")
            self.stop_button.config(state="disabled")
            elapsed = float(payload.get("elapsed", 0.0))
            frames = int(payload.get("frames", 0))
            self.elapsed_var.set(format_elapsed(elapsed))
            output_path = str(payload.get("output_path", ""))
            self.last_output = Path(output_path) if output_path else None
            output_format = Path(output_path).suffix.upper().lstrip(".") if output_path else self.output_format_var.get()
            self._set_status("status_saved", frames=frames, format=output_format)
            self.file_var.set(output_path)
            sources = payload.get("audio_sources", [])
            if isinstance(sources, list) and sources:
                self._set_audio_mode("audio_on", sources=sources)
            else:
                self._set_audio_mode("audio_off")
            return
        if event == "error":
            self.recording = False
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
            self.start_button.config(state="normal")
            self.stop_button.config(state="disabled")
            self._set_status("status_failed")
            self._set_audio_mode("audio_off")
            messagebox.showerror(self._t("recording_failed"), str(payload.get("message", "Unknown error")))

    def _on_close(self) -> None:
        if self.recording:
            if not messagebox.askyesno(self._t("exit_title"), self._t("exit_message")):
                return
            self.stop_event.set()
            if self.recording_thread is not None:
                self.recording_thread.join(timeout=2.0)
        self.root.destroy()


def run_gui() -> None:
    enable_dpi_awareness()
    root = tk.Tk()
    style = ttk.Style(root)
    if "vista" in style.theme_names():
        style.theme_use("vista")
    RecorderApp(root)
    root.mainloop()


def run_cli_record(
    seconds: float,
    output: Path,
    fps: int,
    quality: int,
    scale: float,
    max_output_key: str,
    custom_width: int,
    custom_height: int,
    region: Rect | None,
    output_format: str = "mp4",
    system_audio: bool = False,
    microphone: bool = False,
) -> None:
    config = CaptureConfig(
        output_path=output,
        region=region or get_virtual_screen_rect(),
        fps=fps,
        quality=quality,
        scale=scale,
        max_output_size=output_resolution_size(max_output_key, custom_width, custom_height),
        output_format=output_format,
        audio=AudioCaptureConfig(system_audio=system_audio, microphone=microphone)
        if system_audio or microphone
        else None,
    )
    result = capture_session(config, threading.Event(), max_seconds=seconds)
    print(
        json.dumps(
            {
                "output_path": str(result.output_path),
                "frames": result.frames,
                "elapsed": round(result.elapsed, 2),
                "width": result.width,
                "height": result.height,
            }
        )
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Small screen recorder for Windows.")
    default_fps = recommended_default_fps()
    parser.add_argument("--record-seconds", type=float, help="Run a headless recording for the given number of seconds.")
    parser.add_argument("--output", type=Path, help="Output media path for headless recording.")
    parser.add_argument("--format", choices=("mp4", "avi"), default="mp4", help="Final output format.")
    parser.add_argument("--fps", type=int, default=default_fps, help="Capture FPS.")
    parser.add_argument("--quality", type=int, default=DEFAULT_QUALITY, help="Capture quality.")
    parser.add_argument("--scale", choices=("100%", "75%", "50%"), default=DEFAULT_SCALE_LABEL, help="Resize frames before saving.")
    parser.add_argument(
        "--max-output",
        choices=tuple(OUTPUT_RESOLUTION_PRESETS),
        default=DEFAULT_OUTPUT_RESOLUTION_KEY,
        help="Maximum output resolution preset.",
    )
    parser.add_argument("--custom-width", type=int, default=DEFAULT_CUSTOM_OUTPUT_WIDTH, help="Custom output width.")
    parser.add_argument("--custom-height", type=int, default=DEFAULT_CUSTOM_OUTPUT_HEIGHT, help="Custom output height.")
    parser.add_argument("--region", help="Capture region as left,top,right,bottom.")
    parser.add_argument("--system-audio", action="store_true", help="Include default system audio loopback.")
    parser.add_argument("--microphone", action="store_true", help="Include default microphone input.")
    parser.add_argument("--inspect", type=Path, help="Inspect a media file and print basic metadata.")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    enable_dpi_awareness()

    if args.inspect:
        print(json.dumps(inspect_media(args.inspect)))
        return
    if args.record_seconds is not None:
        output = args.output or (Path.cwd() / f"mini_screen_record_test.{args.format}")
        output_format = args.format
        if output.suffix.lower() in {".mp4", ".avi"}:
            output_format = output.suffix.lower().lstrip(".")
        elif output.suffix == "":
            output = output.with_suffix(f".{output_format}")
        region = parse_region(args.region) if args.region else None
        try:
            run_cli_record(
                args.record_seconds,
                output,
                args.fps,
                args.quality,
                scale_from_label(args.scale),
                args.max_output,
                args.custom_width,
                args.custom_height,
                region,
                output_format=output_format,
                system_audio=args.system_audio,
                microphone=args.microphone,
            )
        except Exception as exc:
            raise SystemExit(str(exc))
        return
    run_gui()


if __name__ == "__main__":
    main()
