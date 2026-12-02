"""
SILICON OVERLOAD // CPU SIM
Self-contained Pygame simulation + Python Auto-Updater + Secret Antivirus Rocket Mini-Game.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import random
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import wave
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Set, Tuple

import pygame

# ==============================================================================
# CONFIGURATION & CONSTANTS
# ==============================================================================
APP_TITLE = "SILICON OVERLOAD // CPU SIM"
APP_VERSION = "3.3.4"
REMOTE_MANIFEST_URL = (
    "https://raw.githubusercontent.com/mudinda-games/silicon-overload/refs/heads/main/main/version.json"
)

SCREEN_W = 1280
SCREEN_H = 760
BASE_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
SAVE_FILE_PATH = os.path.join(BASE_DIR, "save_data.json")
TEMP_AUDIO_DIR = os.path.join(BASE_DIR, ".cpu_sim_audio")

THEMES: Dict[str, Dict[str, Tuple[int, int, int]]] = {
    "CYBER_CYAN": {
        "bg": (10, 14, 22),
        "panel": (18, 25, 38),
        "panel_alt": (25, 35, 52),
        "border": (44, 66, 94),
        "accent": (46, 214, 255),
        "accent_2": (132, 118, 255),
        "text": (228, 238, 248),
        "muted": (132, 152, 176),
        "good": (58, 224, 142),
        "warn": (255, 196, 62),
        "bad": (255, 82, 102),
    },
    "GREEN_CRT": {
        "bg": (7, 16, 10),
        "panel": (12, 26, 16),
        "panel_alt": (18, 38, 24),
        "border": (38, 88, 52),
        "accent": (72, 255, 128),
        "accent_2": (36, 196, 112),
        "text": (198, 255, 212),
        "muted": (106, 164, 120),
        "good": (110, 255, 148),
        "warn": (236, 214, 72),
        "bad": (255, 96, 88),
    },
    "AMBER_TERM": {
        "bg": (18, 13, 6),
        "panel": (28, 20, 10),
        "panel_alt": (38, 28, 14),
        "border": (96, 68, 28),
        "accent": (255, 178, 48),
        "accent_2": (255, 122, 42),
        "text": (255, 234, 192),
        "muted": (168, 136, 92),
        "good": (136, 224, 96),
        "warn": (255, 196, 56),
        "bad": (255, 78, 68),
    },
    "ARCTIC_FROST": {
        "bg": (12, 18, 26),
        "panel": (20, 29, 42),
        "panel_alt": (28, 40, 56),
        "border": (64, 92, 124),
        "accent": (138, 218, 255),
        "accent_2": (176, 198, 255),
        "text": (238, 246, 255),
        "muted": (146, 168, 192),
        "good": (84, 226, 172),
        "warn": (255, 204, 88),
        "bad": (255, 96, 118),
    },
    "MIDNIGHT_HACKER": {
        "bg": (11, 7, 20),
        "panel": (21, 14, 38),
        "panel_alt": (31, 21, 56),
        "border": (86, 52, 148),
        "accent": (192, 112, 255),
        "accent_2": (124, 244, 212),
        "text": (238, 228, 255),
        "muted": (148, 126, 184),
        "good": (98, 242, 178),
        "warn": (255, 198, 72),
        "bad": (255, 76, 128),
    },
    "GOLDEN_SILICON": {
        "bg": (18, 14, 6),
        "panel": (32, 25, 11),
        "panel_alt": (46, 36, 16),
        "border": (168, 132, 42),
        "accent": (255, 215, 64),
        "accent_2": (255, 244, 168),
        "text": (255, 248, 224),
        "muted": (194, 172, 112),
        "good": (128, 242, 134),
        "warn": (255, 176, 48),
        "bad": (255, 84, 84),
    },
}

DIFFICULTY_PRESETS: Dict[str, Dict[str, object]] = {
    "ECO": {
        "label": "Eco Mode",
        "heat_scale": 0.72,
        "spawn_interval": 3.1,
        "psu_watts": 650.0,
        "score_mult": 0.85,
    },
    "WORKSTATION": {
        "label": "Workstation",
        "heat_scale": 1.0,
        "spawn_interval": 2.3,
        "psu_watts": 550.0,
        "score_mult": 1.0,
    },
    "OVERCLOCK": {
        "label": "Overclocked Rage",
        "heat_scale": 1.28,
        "spawn_interval": 1.75,
        "psu_watts": 500.0,
        "score_mult": 1.35,
    },
    "ZERODAY": {
        "label": "Zero-Day Chaos",
        "heat_scale": 1.55,
        "spawn_interval": 1.35,
        "psu_watts": 460.0,
        "score_mult": 1.75,
    },
}


# ==============================================================================
# PROCEDURAL AUDIO ENGINE
# ==============================================================================
class ProceduralAudioEngine:
    """Generates lightweight WAV sound effects and optional ambient system hum."""

    def __init__(self) -> None:
        self.enabled_sfx = True
        self.enabled_ambience = False
        self.available = False
        self.sounds: Dict[str, pygame.mixer.Sound] = {}
        self.ambience_channel: Optional[pygame.mixer.Channel] = None
        self.ambience_sound: Optional[pygame.mixer.Sound] = None

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            os.makedirs(TEMP_AUDIO_DIR, exist_ok=True)
            self._build_library()
            self.available = True
        except Exception:
            self.available = False

    def _make_tone(
        self,
        f_start: float,
        f_end: float,
        duration: float,
        volume: float,
        wave_type: str = "sine",
    ) -> Optional[pygame.mixer.Sound]:
        try:
            sample_rate = 22050
            n_samples = max(1, int(sample_rate * duration))
            safe_name = f"{wave_type}_{int(f_start)}_{int(f_end)}_{int(duration*1000)}_{int(volume*100)}.wav"
            out_path = os.path.join(TEMP_AUDIO_DIR, safe_name)

            if not os.path.exists(out_path):
                rng = random.Random(int(f_start * 13 + f_end * 7 + n_samples))
                phase = 0.0
                with wave.open(out_path, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(sample_rate)
                    frames = bytearray()
                    for i in range(n_samples):
                        t = i / n_samples
                        env = min(1.0, t / 0.06) * (1.0 - t)
                        freq = f_start + (f_end - f_start) * t
                        phase += (freq / sample_rate) * math.tau
                        if wave_type == "square":
                            raw = 1.0 if math.sin(phase) >= 0 else -1.0
                        elif wave_type == "noise":
                            raw = rng.uniform(-1.0, 1.0) * math.cos(t * math.pi * 0.5)
                        else:
                            raw = math.sin(phase)
                        sample = int(max(-32767, min(32767, raw * env * volume * 32767)))
                        frames.extend(sample.to_bytes(2, byteorder="little", signed=True))
                    wf.writeframes(bytes(frames))
            return pygame.mixer.Sound(out_path)
        except Exception:
            return None

    def _build_library(self) -> None:
        self.sounds["boot"] = self._make_tone(540, 720, 0.07, 0.14, "sine")
        self.sounds["click"] = self._make_tone(620, 480, 0.05, 0.14, "sine")
        self.sounds["assign"] = self._make_tone(380, 680, 0.09, 0.16, "sine")
        self.sounds["done"] = self._make_tone(520, 1040, 0.14, 0.18, "sine")
        self.sounds["chain"] = self._make_tone(660, 1320, 0.18, 0.18, "sine")
        self.sounds["preempt"] = self._make_tone(460, 260, 0.10, 0.15, "square")
        self.sounds["kill"] = self._make_tone(240, 95, 0.16, 0.20, "square")
        self.sounds["fan"] = self._make_tone(190, 440, 0.34, 0.20, "noise")
        self.sounds["defrag"] = self._make_tone(320, 760, 0.24, 0.18, "sine")
        self.sounds["upgrade"] = self._make_tone(440, 990, 0.20, 0.20, "sine")
        self.sounds["laser"] = self._make_tone(960, 380, 0.07, 0.15, "square")
        self.sounds["boom"] = self._make_tone(150, 48, 0.22, 0.23, "noise")
        self.sounds["alert"] = self._make_tone(820, 520, 0.16, 0.20, "square")
        self.sounds["secret"] = self._make_tone(587, 1174, 0.22, 0.20, "sine")
        self.sounds["yeet"] = self._make_tone(780, 140, 0.25, 0.19, "sine")
        self.sounds["meow"] = self._make_tone(640, 880, 0.14, 0.16, "sine")
        self.sounds["honk"] = self._make_tone(310, 295, 0.15, 0.22, "square")
        self.sounds["rick_a"] = self._make_tone(587, 659, 0.14, 0.14, "square")
        self.sounds["rick_b"] = self._make_tone(784, 659, 0.16, 0.14, "square")
        self.sounds["zen"] = self._make_tone(261, 392, 0.65, 0.12, "sine")
        self.ambience_sound = self._make_tone(78, 84, 1.4, 0.06, "sine")

    def play(self, key: str) -> None:
        if not self.available or not self.enabled_sfx:
            return
        snd = self.sounds.get(key)
        if snd is not None:
            try:
                snd.play()
            except Exception:
                pass

    def sync_ambience(self, active: bool) -> None:
        if not self.available or self.ambience_sound is None:
            return
        should_play = active and self.enabled_ambience
        try:
            if should_play:
                if self.ambience_channel is None or not self.ambience_channel.get_busy():
                    self.ambience_channel = self.ambience_sound.play(loops=-1)
            else:
                if self.ambience_channel is not None and self.ambience_channel.get_busy():
                    self.ambience_channel.stop()
        except Exception:
            pass


# ==============================================================================
# PYTHON AUTO-UPDATER
# ==============================================================================
class AutoUpdater:
    """Non-blocking updater supporting git pull or remote version.json manifest."""

    def __init__(self, script_path: str, current_version: str, manifest_url: str) -> None:
        self.script_path = script_path
        self.current_version = current_version
        self.manifest_url = manifest_url
        self.lock = threading.Lock()
        self.overlay_open = False
        self.status = "IDLE"  # IDLE, CHECKING, AVAILABLE, DEGRADING, DOWNLOADING, READY_RESTART, ERROR, UP_TO_DATE
        self.message = "Auto-updater ready."
        self.warning_banner: Optional[str] = None
        self.remote_version: Optional[str] = None
        self.download_url: Optional[str] = None
        self.expected_sha256: Optional[str] = None
        self.release_notes: str = ""
        self.progress: float = 0.0
        self.auto_update_enabled: bool = False
        self.save_auto_update_choice: bool = False
        self.is_git_repo = os.path.isdir(os.path.join(os.path.dirname(script_path), ".git"))
        self.is_frozen = bool(getattr(sys, "frozen", False))
        self._on_degrade_warning: Optional[callable] = None

    def set_degrade_callback(self, cb: Optional[callable]) -> None:
        self._on_degrade_warning = cb

    def configure_auto_update(self, enabled: bool, save_choice: bool) -> None:
        with self.lock:
            self.auto_update_enabled = enabled
            self.save_auto_update_choice = save_choice

    @staticmethod
    def _parse_ver(v: str) -> Tuple[int, ...]:
        parts: List[int] = []
        for token in v.strip().split("."):
            digits = "".join(ch for ch in token if ch.isdigit())
            parts.append(int(digits) if digits else 0)
        return tuple(parts) if parts else (0,)

    def _set_state(
        self,
        status: str,
        message: str,
        progress: Optional[float] = None,
        warning_banner: Optional[str] = None,
    ) -> None:
        with self.lock:
            self.status = status
            self.message = message
            if warning_banner is not None:
                self.warning_banner = warning_banner
            elif status not in ("DEGRADING", "DOWNLOADING", "READY_RESTART"):
                self.warning_banner = None
            if progress is not None:
                self.progress = max(0.0, min(1.0, progress))

    def snapshot(self) -> Dict[str, object]:
        with self.lock:
            return {
            "overlay_open": self.overlay_open,
            "status": self.status,
            "message": self.message,
            "warning_banner": self.warning_banner,
            "remote_version": self.remote_version,
            "release_notes": self.release_notes,
            "progress": self.progress,
            "auto_update_enabled": self.auto_update_enabled,
            "save_auto_update_choice": self.save_auto_update_choice,
            "is_git_repo": self.is_git_repo,
            "is_frozen": self.is_frozen,
        }

    def check_async(self, show_overlay: bool = True) -> None:
        with self.lock:
            if show_overlay:
                self.overlay_open = True
            if self.status in ("CHECKING", "DOWNLOADING", "DEGRADING"):
                return
            self.status = "CHECKING"
            self.message = "Checking remote version manifest..."
            self.warning_banner = None
            self.progress = 0.15

        threading.Thread(target=self._check_worker, daemon=True).start()

    def _check_worker(self) -> None:
        try:
            if self.is_git_repo:
                repo_dir = os.path.dirname(self.script_path)
                proc = subprocess.run(
                    ["git", "rev-list", "--count", "HEAD..@{u}"],
                    cwd=repo_dir,
                    capture_output=True,
                    text=True,
                    timeout=6,
                )
                if proc.returncode == 0:
                    behind = int(proc.stdout.strip() or "0")
                    if behind > 0:
                        with self.lock:
                            self.remote_version = f"git+{behind}"
                            self.download_url = "__GIT_PULL__"
                            self.release_notes = f"Git remote is {behind} commit(s) ahead."
                            self.status = "AVAILABLE"
                            self.message = f"Git update available ({behind} commit(s) behind)."
                            self.progress = 1.0
                        return

            req = urllib.request.Request(
                self.manifest_url,
                headers={"User-Agent": f"SiliconOverload/{self.current_version}"},
            )
            with urllib.request.urlopen(req, timeout=7) as resp:
                raw_text = resp.read().decode("utf-8")
            data = json.loads(raw_text)
            if not isinstance(data, dict):
                raise ValueError("Manifest JSON root must be an object")

            remote_ver = str(data.get("version") or data.get("latest_version") or "").strip()
            dl_url = str(data.get("url", "")).strip()
            sha = str(data.get("sha256", "")).strip().lower()
            notes = str(data.get("notes", "")).strip()

            if not remote_ver:
                raise ValueError("Missing 'version' field in version.json")

            local_tuple = self._parse_ver(self.current_version)
            remote_tuple = self._parse_ver(remote_ver)

            if local_tuple > remote_tuple:
                warn_msg = f"invalid version, degrading: local v{self.current_version} > remote v{remote_ver}"
                with self.lock:
                    self.remote_version = remote_ver
                    self.download_url = dl_url
                    self.expected_sha256 = sha
                    self.release_notes = notes or f"Restoring approved release v{remote_ver}."
                    self.overlay_open = True
                    self.status = "DEGRADING"
                    self.warning_banner = warn_msg
                    self.message = f"{warn_msg} — preparing downgrade..."
                    self.progress = 0.25
                if self._on_degrade_warning is not None:
                    try:
                        self._on_degrade_warning(warn_msg)
                    except Exception:
                        pass
                # Immediately start the downgrade download/restore flow
                self._install_worker(is_degrade=True)
            elif remote_tuple > local_tuple:
                with self.lock:
                    self.remote_version = remote_ver
                    self.download_url = dl_url
                    self.expected_sha256 = sha
                    self.release_notes = notes
                    self.status = "AVAILABLE"
                    self.message = f"new version detected, auto-update? (v{remote_ver} vs v{self.current_version})"
                    self.progress = 1.0
                    should_auto = self.auto_update_enabled
                if should_auto:
                    self.install_async()
            else:
                self._set_state("UP_TO_DATE", f"Already up to date (v{self.current_version}).", 1.0)
        except urllib.error.URLError as exc:
            self._set_state("ERROR", f"Offline or network unreachable: {exc.reason}", 0.0)
        except Exception as exc:
            self._set_state("ERROR", f"Update check fallback: {exc}", 0.0)

    def install_async(self) -> None:
        with self.lock:
            if self.status not in ("AVAILABLE", "DEGRADING"):
                return
            is_deg = self.status == "DEGRADING"
            self.status = "DEGRADING" if is_deg else "DOWNLOADING"
            self.message = (
                "invalid version, degrading — downloading target release..."
                if is_deg
                else "Downloading & verifying update..."
            )
            self.progress = 0.25
        threading.Thread(target=self._install_worker, kwargs={"is_degrade": is_deg}, daemon=True).start()

    def _install_worker(self, is_degrade: bool = False) -> None:
        try:
            with self.lock:
                dl_url = self.download_url
                expected_sha = self.expected_sha256
                warn_banner = self.warning_banner

            if dl_url == "__GIT_PULL__":
                repo_dir = os.path.dirname(self.script_path)
                res = subprocess.run(["git", "pull", "--ff-only"], cwd=repo_dir, capture_output=True, text=True, timeout=20)
                if res.returncode != 0:
                    raise RuntimeError(res.stderr.strip() or "git pull failed")
                self._set_state("READY_RESTART", "Git pull succeeded. Ready to restart!", 1.0, warning_banner=warn_banner)
                return

            if not dl_url or not dl_url.startswith(("https://", "http://")):
                raise ValueError("Invalid or missing download URL in version.json")

            req = urllib.request.Request(dl_url, headers={"User-Agent": f"SiliconOverload/{self.current_version}"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                payload = resp.read()
            self._set_state(
                "DEGRADING" if is_degrade else "DOWNLOADING",
                "Verifying file integrity (SHA-256)...",
                0.65,
                warning_banner=warn_banner,
            )

            if not payload or len(payload) < 500:
                raise ValueError("Downloaded payload too small or empty")

            actual_sha = hashlib.sha256(payload).hexdigest().lower()
            if expected_sha and actual_sha != expected_sha:
                raise ValueError("SHA-256 checksum mismatch! Aborting transfer.")

            if self.is_frozen:
                downloads_dir = os.path.join(os.path.expanduser("~"), "Downloads")
                os.makedirs(downloads_dir, exist_ok=True)
                target_name = os.path.basename(dl_url.split("?")[0]) or "CpuSim_Release.exe"
                out_path = os.path.join(downloads_dir, target_name)
                with open(out_path, "wb") as fh:
                    fh.write(payload)
                self._set_state(
                    "READY_RESTART",
                    f"Saved release package to {out_path}. Restart to apply.",
                    1.0,
                    warning_banner=warn_banner,
                )
                return

            # Compile-check before touching live script
            tmp_path = self.script_path + ".tmp_update"
            bak_path = self.script_path + ".bak"
            with open(tmp_path, "wb") as fh:
                fh.write(payload)

            compile(payload.decode("utf-8"), tmp_path, "exec")
            self._set_state(
                "DEGRADING" if is_degrade else "DOWNLOADING",
                "Backing up current script & applying target release...",
                0.88,
                warning_banner=warn_banner,
            )

            if os.path.exists(self.script_path):
                with open(self.script_path, "rb") as src, open(bak_path, "wb") as dst:
                    dst.write(src.read())

            os.replace(tmp_path, self.script_path)

            # Ensure the installed script's APP_VERSION matches the exact "version" field from JSON
            with self.lock:
                target_ver = (self.remote_version or "").strip()
            if target_ver and not target_ver.startswith("git+"):
                try:
                    with open(self.script_path, "r", encoding="utf-8") as rf:
                        updated_src = rf.read()
                    lines = updated_src.splitlines(keepends=True)
                    replaced = False
                    for i, line in enumerate(lines):
                        stripped = line.lstrip()
                        if stripped.startswith("APP_VERSION") and "=" in stripped:
                            indent = line[: len(line) - len(stripped)]
                            eol = "\r\n" if line.endswith("\r\n") else ("\n" if line.endswith("\n") else "")
                            lines[i] = f'{indent}APP_VERSION = "{target_ver}"{eol}'
                            replaced = True
                            break
                    if not replaced:
                        lines.insert(0, f'APP_VERSION = "{target_ver}"\n')
                    candidate_code = "".join(lines)
                    compile(candidate_code, self.script_path, "exec")
                    with open(self.script_path, "w", encoding="utf-8") as wf:
                        wf.write(candidate_code)
                except Exception:
                    pass

            done_msg = (
                f"invalid version, degrading complete (v{target_ver} installed). Restart to apply!"
                if is_degrade
                else "Update installed cleanly! Restart to apply."
            )
            self._set_state("READY_RESTART", done_msg, 1.0, warning_banner=warn_banner)
        except Exception as exc:
            tmp_path = self.script_path + ".tmp_update"
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            self._set_state("ERROR", f"Transfer failed (safely rolled back): {exc}", 0.0)

    def restart_application(self) -> None:
        pygame.mixer.quit()
        pygame.quit()
        os.execv(sys.executable, [sys.executable] + sys.argv)


# ==============================================================================
# SIMULATION DATA STRUCTURES
# ==============================================================================
@dataclass
class ProcessTask:
    pid: int
    name: str
    kind: str  # "APP", "BG", "MALWARE"
    cycles_left: float
    cycles_total: float
    ram_mb: float
    heat_rate: float
    watts: float
    priority: int  # 1 (Low) .. 4 (Critical)
    deadline: float
    child_name: Optional[str] = None
    child_kind: str = "APP"
    unlocked_boost: bool = False
    color: Tuple[int, int, int] = (46, 214, 255)

    @property
    def progress(self) -> float:
        if self.cycles_total <= 0:
            return 1.0
        return max(0.0, min(1.0, 1.0 - (self.cycles_left / self.cycles_total)))


@dataclass
class CpuCore:
    core_id: int
    temp: float = 42.0
    load_pct: float = 0.0
    watts: float = 6.0
    context_switch_cd: float = 0.0
    tasks: List[ProcessTask] = field(default_factory=list)


@dataclass
class FloatingPopup:
    x: float
    y: float
    text: str
    color: Tuple[int, int, int]
    life: float = 1.15


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    color: Tuple[int, int, int]
    size: float
    life: float = 0.65


@dataclass
class AVLaser:
    x: float
    y: float
    vx: float
    vy: float
    life: float = 1.2


@dataclass
class AVEnemy:
    eid: int
    x: float
    y: float
    vx: float
    vy: float
    radius: float = 20.0
    hp: int = 2
    hit_flash: float = 0.0
    phase: float = field(default_factory=lambda: random.uniform(0, math.tau))


# ==============================================================================
# SECRET MANAGER (50 DISCOVERABLE SECRETS)
# ==============================================================================
SECRET_CATALOG: Dict[int, str] = {
    1: "Konami God-Mode Silicon",
    2: "SUDO Root Privileges",
    3: "200% Overvolt Lightning",
    4: "Prank BSOD Wink",
    5: "Motherboard Coffee Spill",
    6: "Matrix Code Rain",
    7: "Chiptune Rickroll",
    8: "DOOM.EXE Quad-Core Summon",
    9: "404 Core Not Found",
    10: "Sub-Zero Nitrogen Chill",
    11: "BIOS Backdoor Panel",
    12: "LN2 Emergency Dump",
    13: "Download More RAM (+4GB)",
    14: "Dev Changelog Console",
    15: "Telemetry Mini-Pong",
    16: "Clippy Crash Assistant",
    17: "Golden Bitcoin Miner",
    18: "Emergency Task Manager",
    19: "Void Process Yeet",
    20: "Antivirus Chain Vaporizer",
    21: "Zen Mode Screensaver",
    22: "Edge of Meltdown (+5% Limit)",
    23: "Bloatware Purge 2x Frenzy",
    24: "Quad-Channel Gold Synergy",
    25: "1% Miracle Recovery",
    26: "Midnight Hacker Theme",
    27: "Friday Deploy Chaos",
    28: "DEFRAG Memory Snake",
    29: "BIOS_DUMP Audio Visualizer",
    30: "RGB Gamer Lighting",
    31: "8-Bit Potato Mode",
    32: "100% Jet-Engine Turbo Fan",
    33: "ASCII Cat.exe Pet",
    34: "Rogue Goose.exe Catch",
    35: "Core 0 SOS Morse LED",
    36: "Event Log PING Latency",
    37: "Australia Upside-Down Core",
    38: "Windows 95 Classic Bevel",
    39: "Bouncing DVD Logo",
    40: "IT'S OVER 9000! Overclock",
    41: "PSU Wire-Cut Defusal",
    42: "Queue Gravity Stack",
    43: "Mirror Layout Flip",
    44: "PACMAN.EXE Bloat Eater",
    45: "BSOD Happy Face :) Extra Life",
    46: "Synthetic Benchmark Stress",
    47: "Nyan Rainbow Trail",
    48: "Phantom Core 4",
    49: "Arcade Credits Roll",
    50: "50/50 CPU Architect Master",
}


class SecretManager:
    """Centralized tracker for all 50 Easter eggs, codes, timers, and persistent unlocks."""

    KONAMI_SEQ = [
        pygame.K_UP,
        pygame.K_UP,
        pygame.K_DOWN,
        pygame.K_DOWN,
        pygame.K_LEFT,
        pygame.K_RIGHT,
        pygame.K_LEFT,
        pygame.K_RIGHT,
        pygame.K_b,
        pygame.K_a,
    ]

    def __init__(self, app: "SiliconOverloadApp") -> None:
        self.app = app
        saved_ids = app.meta.get("unlocked_secrets", [])
        self.unlocked: Set[int] = {int(x) for x in saved_ids if 1 <= int(x) <= 50}
        self.key_history: List[int] = []
        self.text_buffer: str = ""

        # Click / interaction counters
        self.logo_clicks: List[float] = []
        self.temp_clicks: int = 0
        self.empty_rclicks: int = 0
        self.core_rclicks: Dict[int, List[float]] = {0: [], 1: [], 2: [], 3: []}
        self.defrag_last_click: float = 0.0
        self.kill_timestamps: List[float] = []

        # Active timed modes / flags
        self.god_mode_timer: float = 0.0
        self.sudo_timer: float = 0.0
        self.overvolt_timer: float = 0.0
        self.coffee_timer: float = 0.0
        self.matrix_timer: float = 0.0
        self.rick_timer: float = 0.0
        self.rick_beat_timer: float = 0.0
        self.rick_step: int = 0
        self.core404_timer: float = 0.0
        self.core404_buff_timer: float = 0.0
        self.zen_idle_timer: float = 0.0
        self.zen_active: bool = False
        self.meltdown_timer: float = 0.0
        self.frenzy_timer: float = 0.0
        self.nyan_timer: float = 0.0
        self.phantom_core_timer: float = 0.0
        self.turbo_locked: bool = False
        self.rgb_mode: bool = False
        self.potato_mode: bool = False
        self.win95_mode: bool = False
        self.gravity_mode: bool = False
        self.mirror_mode: bool = False
        self.visualizer_mode: bool = False
        self.australia_cores: Set[int] = set()
        self.void_yeet_used: bool = False
        self.bsod_second_chance_used: bool = False
        self.bsod_happy: bool = False
        self.prank_bsod_timer: float = 0.0
        self.ping_flash_timer: float = 0.0
        self.over9000_timer: float = 0.0

        # Overlays & sub-entities
        self.bios_open: bool = False
        self.bios_voltage: float = 1.25
        self.bios_fan_curve: float = 1.0
        self.dev_console_open: bool = False
        self.taskmgr_open: bool = False
        self.wirecut_open: bool = False
        self.wirecut_safe_wire: str = "BLUE"
        self.benchmark_timer: float = 0.0

        # Mini-games & screen entities
        self.pong_active: bool = False
        self.pong_ball_x: float = 0.5
        self.pong_ball_y: float = 0.5
        self.pong_vx: float = 0.65
        self.pong_vy: float = 0.42
        self.pong_pad_y: float = 0.5
        self.pong_ai_y: float = 0.5
        self.pong_score: int = 0

        self.snake_active: bool = False
        self.snake_body: List[Tuple[int, int]] = [(5, 4), (4, 4), (3, 4)]
        self.snake_dir: Tuple[int, int] = (1, 0)
        self.snake_food: Tuple[int, int] = (9, 4)
        self.snake_step_timer: float = 0.0
        self.snake_eaten: int = 0

        self.clippy_active: bool = False
        self.clippy_x: float = SCREEN_W - 220
        self.clippy_y: float = 110

        self.dvd_active: bool = False
        self.dvd_x: float = 320.0
        self.dvd_y: float = 220.0
        self.dvd_vx: float = 175.0
        self.dvd_vy: float = 135.0
        self.dvd_hue: float = 0.0

        self.cat_active: bool = False
        self.cat_x: float = 840.0
        self.cat_dir: float = 1.0

        self.goose_active: bool = False
        self.goose_x: float = 950.0
        self.goose_y: float = 180.0
        self.goose_drag_pid: Optional[int] = None

        self.credits_active: bool = False
        self.credits_timer: float = 0.0
        self.credits_lines: List[str] = [
            "=== SILICON OVERLOAD // ARCHITECT CREDITS ===",
            "KERNEL DESIGN & SCHEDULER: MUDINDA GAMES",
            "THERMAL PHYSICS & SYNTH AUDIO: PYTHON + PYGAME",
            "50/50 SECRET HUNTERS HALL OF FAME: YOU!",
            "THANKS FOR KEEPING THE SILICON FROM MELTING!",
        ]

        # Matrix rain columns
        self.matrix_drops: List[float] = [random.uniform(-SCREEN_H, 0) for _ in range(64)]

    def unlock(self, sid: int, custom_toast: Optional[str] = None) -> None:
        if not (1 <= sid <= 50):
            return
        first_time = sid not in self.unlocked
        self.unlocked.add(sid)
        title = SECRET_CATALOG.get(sid, f"Secret #{sid}")
        msg = custom_toast or f"SECRET #{sid:02d}/50: {title}"
        self.app.audio.play("secret")
        self.app.spawn_popup(SCREEN_W * 0.5, 92, msg, (255, 215, 64))
        if first_time:
            self.app.log("SEC", f"Discovered {msg}", (255, 215, 64))
            self.app.meta["unlocked_secrets"] = sorted(self.unlocked)
            self.app._save_meta()
        if len(self.unlocked) >= 50 and 50 not in self.unlocked:
            pass
        if len(self.unlocked) == 49 and 50 not in self.unlocked:
            self.unlocked.add(50)
            self.app.meta["unlocked_secrets"] = sorted(self.unlocked)
            self.app.meta["architect_badge"] = True
            self.app._save_meta()
            self.app.spawn_popup(SCREEN_W * 0.5, 130, "50/50 MASTER: GOLDEN SILICON UNLOCKED!", (255, 215, 64))
            self.app.log("SEC", "50/50 Secrets Discovered! Golden Silicon theme & CPU Architect badge unlocked!", (255, 215, 64))

    def check_calendar_secrets(self) -> None:
        now = datetime.now()
        # #26: Midnight (00:00)
        if now.hour == 0 and now.minute == 0:
            self.app.set_theme("MIDNIGHT_HACKER")
            self.unlock(26, "MIDNIGHT HACKER THEME ACTIVATED (00:00)!")
        # #27: Friday Deploy
        if now.weekday() == 4:
            self.unlock(27, "FRIDAY DEPLOY CHAOS! Hotfix wave incoming!")
            for p_name in ("HOTFIX_PROD_V2.exe", "ROLLBACK_MIGRATION.exe", "FRIDAY_DEPLOY.exe"):
                if len(self.app.ready_queue) < 10:
                    self.app.ready_queue.append(
                        ProcessTask(
                            pid=self.app.next_pid,
                            name=p_name,
                            kind="APP",
                            cycles_left=26.0,
                            cycles_total=26.0,
                            ram_mb=512.0,
                            heat_rate=4.8 * self.app.heat_scale,
                            watts=28.0,
                            priority=4,
                            deadline=18.0,
                            color=self.app.C["warn"],
                        )
                    )
                    self.app.next_pid += 1

    def on_key_down(self, event: pygame.event.Event) -> bool:
        mods = pygame.key.get_mods()
        # #18: SHIFT + ALT + DEL -> Emergency Task Manager
        if (mods & pygame.KMOD_SHIFT) and (mods & pygame.KMOD_ALT) and event.key in (pygame.K_DELETE, pygame.K_BACKSPACE):
            self.taskmgr_open = not self.taskmgr_open
            if self.taskmgr_open:
                self.unlock(18, "EMERGENCY TASK MANAGER (TIME FROZEN)!")
            return True

        # #29: M + V -> Audio Visualizer
        keys = pygame.key.get_pressed()
        if (keys[pygame.K_m] and event.key == pygame.K_v) or (keys[pygame.K_v] and event.key == pygame.K_m):
            self.visualizer_mode = not self.visualizer_mode
            self.unlock(29, "BIOS_DUMP AUDIO VISUALIZER TOGGLED!")
            return True

        # Konami sequence (#1)
        self.key_history.append(event.key)
        if len(self.key_history) > len(self.KONAMI_SEQ):
            self.key_history.pop(0)
        if self.key_history == self.KONAMI_SEQ:
            self.key_history.clear()
            self.god_mode_timer = 30.0
            self.app.cycles += 500
            self.app.total_cycles_earned += 500
            self.unlock(1, "KONAMI CODE! GOD-MODE SILICON (30s) +500 CYC!")
            return True

        # Typing buffer for word codes
        if event.unicode and event.unicode.isalnum():
            self.text_buffer = (self.text_buffer + event.unicode.lower())[-20:]
            self._evaluate_text_codes()

        return False

    def _evaluate_text_codes(self) -> None:
        buf = self.text_buffer
        matched = False

        if buf.endswith("sudo"):
            self.sudo_timer = 25.0
            self.unlock(2, "SUDO GRANTED: Root kill without stability penalty (25s)!")
            matched = True
        elif buf.endswith("overvolt"):
            self.overvolt_timer = 18.0
            self.unlock(3, "OVERVOLT 200% SPEED + PURPLE LIGHTNING (18s)!")
            matched = True
        elif buf.endswith("bluescreen"):
            self.prank_bsod_timer = 2.6
            self.app.cycles += 150
            self.unlock(4, "FAKE BSOD PRANK! ;) +150 CYC!")
            matched = True
        elif buf.endswith("coffee"):
            self.coffee_timer = 16.0
            self.unlock(5, "COFFEE ON MOTHERBOARD! +25% speed -> sticky keys!")
            matched = True
        elif buf.endswith("matrix"):
            self.matrix_timer = 20.0
            self.unlock(6, "MATRIX CODE RAIN ACTIVATED (20s)!")
            matched = True
        elif buf.endswith("rick") or buf.endswith("nevergonna"):
            self.rick_timer = 18.0
            self.rick_beat_timer = 0.0
            if len(self.app.ready_queue) < 10:
                self.app.ready_queue.insert(
                    0,
                    ProcessTask(
                        pid=self.app.next_pid,
                        name="rickroll.exe",
                        kind="BG",
                        cycles_left=20.0,
                        cycles_total=20.0,
                        ram_mb=256.0,
                        heat_rate=2.2,
                        watts=15.0,
                        priority=2,
                        deadline=25.0,
                        color=(255, 120, 220),
                    ),
                )
                self.app.next_pid += 1
            self.unlock(7, "NEVER GONNA GIVE YOUR CPU UP! (rickroll.exe)")
            matched = True
        elif buf.endswith("666"):
            self.unlock(8, "DOOM.EXE SUMMONED ACROSS ALL 4 CORES!")
            for core in self.app.cores:
                core.tasks.clear()
                core.tasks.append(
                    ProcessTask(
                        pid=self.app.next_pid,
                        name="doom.exe",
                        kind="APP",
                        cycles_left=40.0,
                        cycles_total=40.0,
                        ram_mb=666.0,
                        heat_rate=6.66,
                        watts=45.0,
                        priority=4,
                        deadline=30.0,
                        color=(255, 64, 48),
                    )
                )
            self.app.next_pid += 1
            matched = True
        elif buf.endswith("404"):
            self.core404_timer = 10.0
            self.core404_buff_timer = 0.0
            if len(self.app.cores) > 2:
                for tk in list(self.app.cores[2].tasks):
                    self.app.used_ram_gb = max(1.0, self.app.used_ram_gb - tk.ram_mb / 1024.0)
                    self.app.ready_queue.insert(0, tk)
                self.app.cores[2].tasks.clear()
            self.unlock(9, "404: CORE #3 NOT FOUND FOR 10 SECONDS!")
            matched = True
        elif buf.endswith("chill"):
            for c in self.app.cores:
                c.temp = 0.0
                self.app.spawn_particles(150 + c.core_id * 200, 180, (160, 235, 255), 14)
            self.unlock(10, "SUB-ZERO NITROGEN CHILL: ALL CORES 0.0°C!")
            matched = True
        elif buf.endswith("rgb"):
            self.rgb_mode = not self.rgb_mode
            self.unlock(30, "RGB GAMER LIGHTING (+10% IMAGINARY FPS)!")
            matched = True
        elif buf.endswith("potato"):
            self.potato_mode = not self.potato_mode
            self.unlock(31, "8-BIT POTATO GRAPHICS (-30% HEAT)!")
            matched = True
        elif buf.endswith("win95"):
            self.win95_mode = not self.win95_mode
            self.unlock(38, "WINDOWS 95 CLASSIC BEVEL MODE!")
            matched = True
        elif buf.endswith("dvd"):
            self.dvd_active = not self.dvd_active
            self.dvd_x, self.dvd_y = 320.0, 220.0
            self.unlock(39, "BOUNCING DVD LOGO SPAWNED! Hit a corner for +5,000 CYC!")
            matched = True
        elif buf.endswith("gravity"):
            self.gravity_mode = not self.gravity_mode
            self.unlock(42, "QUEUE GRAVITY STACK TOGGLED!")
            matched = True
        elif buf.endswith("mirror"):
            self.mirror_mode = not self.mirror_mode
            self.unlock(43, "MIRROR LAYOUT FLIP TOGGLED!")
            matched = True
        elif buf.endswith("pacman"):
            if len(self.app.ready_queue) < 10:
                self.app.ready_queue.insert(
                    0,
                    ProcessTask(
                        pid=self.app.next_pid,
                        name="pacman.exe",
                        kind="APP",
                        cycles_left=22.0,
                        cycles_total=22.0,
                        ram_mb=256.0,
                        heat_rate=2.5,
                        watts=16.0,
                        priority=3,
                        deadline=25.0,
                        color=(255, 230, 40),
                    ),
                )
                self.app.next_pid += 1
            self.unlock(44, "PACMAN.EXE SPAWNED! Eating bloatware in queue!")
            matched = True
        elif buf.endswith("nyan"):
            self.nyan_timer = 16.0
            self.unlock(47, "NYAN RAINBOW TRAIL ACTIVATED (16s)!")
            matched = True
        elif buf.endswith("credits"):
            self.credits_active = True
            self.credits_timer = 14.0
            self.app.cycles += 100
            self.unlock(49, "ARCADE CREDITS ROLLING IN LOG (+100 CYC)!")
            matched = True

        if matched:
            self.text_buffer = ""

    def update(self, dt: float) -> None:
        app = self.app
        self.god_mode_timer = max(0.0, self.god_mode_timer - dt)
        self.sudo_timer = max(0.0, self.sudo_timer - dt)
        self.overvolt_timer = max(0.0, self.overvolt_timer - dt)
        self.coffee_timer = max(0.0, self.coffee_timer - dt)
        self.matrix_timer = max(0.0, self.matrix_timer - dt)
        self.nyan_timer = max(0.0, self.nyan_timer - dt)
        self.prank_bsod_timer = max(0.0, self.prank_bsod_timer - dt)
        self.ping_flash_timer = max(0.0, self.ping_flash_timer - dt)
        self.over9000_timer = max(0.0, self.over9000_timer - dt)

        if self.phantom_core_timer > 0.0:
            self.phantom_core_timer = max(0.0, self.phantom_core_timer - dt)
            if self.phantom_core_timer == 0.0 and len(app.cores) > 4:
                extra = app.cores.pop()
                for tk in extra.tasks:
                    app.used_ram_gb = max(1.0, app.used_ram_gb - tk.ram_mb / 1024.0)
                    app.ready_queue.insert(0, tk)
                app.log("INFO", "Phantom Core #5 phased out of silicon.", app.C["muted"])

        if self.core404_timer > 0.0:
            self.core404_timer = max(0.0, self.core404_timer - dt)
            if self.core404_timer == 0.0:
                self.core404_buff_timer = 15.0
                app.log("INFO", "Core #3 restored from 404 void with 2x clock boost (15s)!", app.C["good"])
        else:
            self.core404_buff_timer = max(0.0, self.core404_buff_timer - dt)

        # #7: Rickroll chiptune pulse
        if self.rick_timer > 0.0:
            self.rick_timer = max(0.0, self.rick_timer - dt)
            self.rick_beat_timer -= dt
            if self.rick_beat_timer <= 0.0:
                self.rick_beat_timer = 0.24
                app.audio.play("rick_a" if self.rick_step % 2 == 0 else "rick_b")
                self.rick_step += 1

        # #6: Matrix rain update
        if self.matrix_timer > 0.0:
            for i in range(len(self.matrix_drops)):
                self.matrix_drops[i] += 260.0 * dt
                if self.matrix_drops[i] > SCREEN_H:
                    self.matrix_drops[i] = random.uniform(-160.0, -10.0)

        # #49: Arcade credits scroll
        if self.credits_active:
            self.credits_timer -= dt
            if self.credits_timer <= 0.0:
                self.credits_active = False

        # #46: Synthetic benchmark stress test
        if self.benchmark_timer > 0.0:
            self.benchmark_timer = max(0.0, self.benchmark_timer - dt)
            for c in app.cores:
                c.temp = min(app.critical_temp - 1.5, c.temp + 4.5 * dt)
                c.load_pct = 99.0
            if self.benchmark_timer == 0.0:
                bonus = int(app.stability * 2.5)
                app.cycles += bonus
                app.total_cycles_earned += bonus
                app.spawn_popup(SCREEN_W * 0.5, 220, f"BENCHMARK PASSED +{bonus} CYC!", app.C["good"])
                app.log("INFO", f"Synthetic benchmark survived! Awarded +{bonus} CYC.", app.C["good"])

        if app.screen_state != "PLAYING":
            return

        # #1: God-Mode Silicon infinite cooling + passive cycles
        if self.god_mode_timer > 0.0:
            for c in app.cores:
                c.temp = max(25.0, c.temp - 25.0 * dt)
            app.cycles += int(18 * dt)

        # #21: Idle all 4 cores for 15s -> Zen Mode
        if all(len(c.tasks) == 0 for c in app.cores):
            self.zen_idle_timer += dt
            if self.zen_idle_timer >= 15.0 and not self.zen_active:
                self.zen_active = True
                app.audio.play("zen")
                self.unlock(21, "ZEN MODE UNLOCKED: Peaceful Silicon Harmony!")
        else:
            self.zen_idle_timer = 0.0
            self.zen_active = False

        # #22: Temp between 98.0 and 99.9 for 10s -> Edge of Meltdown
        mx_t = app.max_core_temp
        if 98.0 <= mx_t <= 99.9:
            self.meltdown_timer += dt
            if self.meltdown_timer >= 10.0:
                self.meltdown_timer = 0.0
                app.critical_temp += 5.0
                self.unlock(22, "EDGE OF MELTDOWN! Thermal limit permanently +5°C!")
        else:
            self.meltdown_timer = max(0.0, self.meltdown_timer - dt * 0.5)

        # #24: Run 4 identical .exe processes at once -> Quad-Channel Synergy
        first_names = [c.tasks[0].name for c in app.cores[:4] if c.tasks]
        if len(first_names) == 4 and len(set(first_names)) == 1:
            if 24 not in self.unlocked:
                self.unlock(24, "QUAD-CHANNEL SYNERGY! 4 identical tasks running +50% speed!")

        # #25: Survive at <= 1.5% stability
        if 0.0 < app.stability <= 1.5 and 25 not in self.unlocked:
            app.stability = min(100.0, app.stability + 25.0)
            self.unlock(25, "MIRACLE RECOVERY AT 1%! +25% Stability restored!")

        # #17: Golden bitcoin_miner.exe passive cycles
        for c in app.cores:
            for tk in c.tasks:
                if tk.name == "bitcoin_miner.exe":
                    app.cycles += 1 if random.random() < 12.0 * dt else 0

        # #44: pacman.exe eats adjacent bloatware in queue
        pac_idx = next((i for i, p in enumerate(app.ready_queue) if p.name == "pacman.exe"), None)
        if pac_idx is not None and random.random() < 2.2 * dt:
            for adj in (pac_idx - 1, pac_idx + 1):
                if 0 <= adj < len(app.ready_queue) and app.ready_queue[adj].kind == "BG":
                    eaten = app.ready_queue.pop(adj)
                    app.cycles += 20
                    app.spawn_popup(960, 180, f"WAKA! Ate {eaten.name} +20c", (255, 230, 40))
                    break

        # #33: cat.exe walker across Ready Queue
        if self.cat_active:
            self.cat_x += self.cat_dir * 52.0 * dt
            if self.cat_x > 1210:
                self.cat_dir = -1.0
            elif self.cat_x < 840:
                self.cat_dir = 1.0
        elif random.random() < 0.012 * dt:
            self.cat_active = True
            self.cat_x = 850.0

        # #34: goose.exe dragging selected process
        if self.goose_active:
            self.goose_x += math.cos(app.uptime * 2.7) * 110.0 * dt
            self.goose_y += math.sin(app.uptime * 3.3) * 75.0 * dt
            self.goose_x = max(780.0, min(1220.0, self.goose_x))
            self.goose_y = max(90.0, min(390.0, self.goose_y))
            if app.ready_queue and random.random() < 1.5 * dt:
                app.selected_pid = random.choice(app.ready_queue).pid
        elif random.random() < 0.010 * dt:
            self.goose_active = True
            app.audio.play("honk")

        # #39: Bouncing DVD logo
        if self.dvd_active:
            self.dvd_hue = (self.dvd_hue + 90.0 * dt) % 360.0
            self.dvd_x += self.dvd_vx * dt
            self.dvd_y += self.dvd_vy * dt
            hit_x = False
            hit_y = False
            if self.dvd_x <= 20:
                self.dvd_x = 20
                self.dvd_vx = abs(self.dvd_vx)
                hit_x = True
            elif self.dvd_x >= SCREEN_W - 110:
                self.dvd_x = SCREEN_W - 110
                self.dvd_vx = -abs(self.dvd_vx)
                hit_x = True
            if self.dvd_y <= 60:
                self.dvd_y = 60
                self.dvd_vy = abs(self.dvd_vy)
                hit_y = True
            elif self.dvd_y >= SCREEN_H - 54:
                self.dvd_y = SCREEN_H - 54
                self.dvd_vy = -abs(self.dvd_vy)
                hit_y = True
            if hit_x and hit_y:
                app.cycles += 5000
                app.total_cycles_earned += 5000
                app.spawn_popup(self.dvd_x + 40, self.dvd_y, "DVD CORNER HIT! +5,000 CYC!", (255, 215, 64))
                app.log("SEC", "DVD Logo hit an exact corner! +5,000 Clock Cycles!", (255, 215, 64))

        # #15: Mini-Pong inside telemetry panel
        if self.pong_active:
            self.pong_ball_x += self.pong_vx * dt
            self.pong_ball_y += self.pong_vy * dt
            if self.pong_ball_y <= 0.08 or self.pong_ball_y >= 0.92:
                self.pong_vy = -self.pong_vy
            self.pong_ai_y += max(-0.85 * dt, min(0.85 * dt, self.pong_ball_y - self.pong_ai_y))
            if self.pong_ball_x <= 0.12 and abs(self.pong_ball_y - self.pong_pad_y) <= 0.22:
                self.pong_vx = abs(self.pong_vx)
                self.pong_score += 1
                app.cycles += 10
            elif self.pong_ball_x >= 0.88 and abs(self.pong_ball_y - self.pong_ai_y) <= 0.22:
                self.pong_vx = -abs(self.pong_vx)
            elif self.pong_ball_x < 0.0 or self.pong_ball_x > 1.0:
                self.pong_ball_x, self.pong_ball_y = 0.5, 0.5
                self.pong_vx = 0.65 if self.pong_vx < 0 else -0.65

        # #28: Memory Snake mini-game
        if self.snake_active:
            self.snake_step_timer += dt
            if self.snake_step_timer >= 0.14:
                self.snake_step_timer = 0.0
                hx, hy = self.snake_body[0]
                nx = (hx + self.snake_dir[0]) % 16
                ny = (hy + self.snake_dir[1]) % 9
                if (nx, ny) in self.snake_body:
                    self.snake_active = False
                    app.log("INFO", f"Memory Snake finished ({self.snake_eaten} RAM blocks defragged).", app.C["good"])
                else:
                    self.snake_body.insert(0, (nx, ny))
                    if (nx, ny) == self.snake_food:
                        self.snake_eaten += 1
                        app.fragmented_ram_gb = max(0.0, app.fragmented_ram_gb - 0.35)
                        app.cycles += 15
                        self.snake_food = (random.randint(0, 15), random.randint(0, 8))
                    else:
                        self.snake_body.pop()

        self.frenzy_timer = max(0.0, self.frenzy_timer - dt)


# ==============================================================================
# MAIN GAME ENGINE
# ==============================================================================
class SiliconOverloadApp:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption(APP_TITLE)

        self.meta = self._load_meta()
        theme_name = self.meta.get("theme", "CYBER_CYAN")
        self.C = THEMES.get(theme_name, THEMES["CYBER_CYAN"])

        self.windowed_scale = float(self.meta.get("window_scale", 1.0))
        self.fullscreen = bool(self.meta.get("fullscreen", False))
        self.screen = self._create_display_surface()
        self.clock = pygame.time.Clock()

        self.font_xl = pygame.font.SysFont("consolas", 30, bold=True)
        self.font_lg = pygame.font.SysFont("consolas", 20, bold=True)
        self.font_md = pygame.font.SysFont("consolas", 16, bold=True)
        self.font_sm = pygame.font.SysFont("consolas", 14)
        self.font_xs = pygame.font.SysFont("consolas", 12)

        self.audio = ProceduralAudioEngine()
        self.audio.enabled_sfx = bool(self.meta.get("sfx", True))
        self.audio.enabled_ambience = bool(self.meta.get("ambience", False))
        self.poll_timer = 0.0
        self.last_logged_update_ver: Optional[str] = None

        self.updater = AutoUpdater(
            script_path=os.path.abspath(__file__) if "__file__" in globals() else os.path.join(BASE_DIR, "silicon_overload.py"),
            current_version=APP_VERSION,
            manifest_url=REMOTE_MANIFEST_URL,
        )
        self.updater.configure_auto_update(
            enabled=bool(self.meta.get("auto_update", False)),
            save_choice=bool(self.meta.get("save_auto_update_option", False)),
        )
        self.updater.set_degrade_callback(
            lambda warn_msg: self.log("WARN", warn_msg, self.C["warn"])
        )
        self.updater.check_async(show_overlay=False)

        self.screen_state = "BOOT"  # BOOT, TITLE, PLAYING, PAUSED, ANTIVIRUS, BSOD
        self.boot_timer = 0.0
        self.boot_lines_shown = 0
        self.boot_steps = [
            "SILICON OVERLOAD BIOS v3.10 // POST INIT...",
            "MEMORY CHECK: 16384 MB DDR5 OK (ECC NOMINAL)",
            "CORES DETECTED: 4 PHYSICAL / SMT READY",
            "THERMAL DIODE ARRAY: ONLINE // PSU TELEMETRY READY",
            "KERNEL SCHEDULER & INTERCEPTOR SUBSYSTEM LOADED",
        ]

        self.ui_rects: Dict[str, pygame.Rect] = {}
        self.popups: List[FloatingPopup] = []
        self.particles: List[Particle] = []
        self.tooltip_lines: List[str] = []

        # Antivirus Rocket Mini-Game state
        self.av_rocket_x = SCREEN_W * 0.5
        self.av_rocket_y = SCREEN_H * 0.78
        self.av_rocket_vx = 0.0
        self.av_rocket_vy = 0.0
        self.av_fire_cd = 0.0
        self.av_kills = 0
        self.av_target_kills = 5
        self.av_victory_timer = 0.0
        self.av_lasers: List[AVLaser] = []
        self.av_enemies: List[AVEnemy] = []
        self.av_next_eid = 1

        self.secrets = SecretManager(self)
        self.init_run_state()

    def _load_meta(self) -> Dict[str, object]:
        defaults: Dict[str, object] = {
            "best_score": 0,
            "best_uptime": 0.0,
            "total_completed": 0,
            "theme": "CYBER_CYAN",
            "difficulty": "WORKSTATION",
            "sfx": True,
            "ambience": False,
            "screen_shake": True,
            "show_fps": True,
            "window_scale": 1.0,
            "fullscreen": False,
            "auto_update": False,
            "save_auto_update_option": False,
        }
        try:
            if os.path.exists(SAVE_FILE_PATH):
                with open(SAVE_FILE_PATH, "r", encoding="utf-8") as fh:
                    loaded = json.load(fh)
                if isinstance(loaded, dict):
                    defaults.update(loaded)
        except Exception:
            pass
        return defaults

    def _save_meta(self) -> None:
        try:
            with open(SAVE_FILE_PATH, "w", encoding="utf-8") as fh:
                json.dump(self.meta, fh, indent=2)
        except Exception:
            pass

    def _create_display_surface(self) -> pygame.Surface:
        if self.fullscreen:
            return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        w = max(960, int(SCREEN_W * self.windowed_scale))
        h = max(600, int(SCREEN_H * self.windowed_scale))
        return pygame.display.set_mode((w, h), pygame.RESIZABLE)

    def apply_display_settings(self) -> None:
        self.meta["window_scale"] = self.windowed_scale
        self.meta["fullscreen"] = self.fullscreen
        self.screen = self._create_display_surface()
        self._save_meta()

    def set_theme(self, theme_key: str) -> None:
        if theme_key in THEMES:
            self.C = THEMES[theme_key]
            self.meta["theme"] = theme_key
            self._save_meta()

    def init_run_state(self) -> None:
        diff_key = str(self.meta.get("difficulty", "WORKSTATION"))
        if diff_key not in DIFFICULTY_PRESETS:
            diff_key = "WORKSTATION"
        self.difficulty_key = diff_key
        preset = DIFFICULTY_PRESETS[diff_key]

        self.ambient_temp = 36.0
        self.throttle_start_temp = 80.0
        self.critical_temp = 105.0
        self.heat_scale = float(preset["heat_scale"])
        self.spawn_interval = float(preset["spawn_interval"])
        self.psu_limit_watts = float(preset["psu_watts"])
        self.score_mult = float(preset["score_mult"])

        self.cores: List[CpuCore] = [CpuCore(core_id=i, temp=40.0 + i * 1.5) for i in range(4)]
        self.ready_queue: List[ProcessTask] = []
        self.selected_pid: Optional[int] = None
        self.dragging_proc: Optional[ProcessTask] = None

        self.next_pid = 101
        self.spawn_timer = 0.4
        self.uptime = 0.0
        self.cycles = 120
        self.total_cycles_earned = 0
        self.completed_count = 0
        self.stability = 100.0

        self.total_ram_gb = 16.0
        self.used_ram_gb = 2.4
        self.fragmented_ram_gb = 0.5
        self.defrag_cd = 0.0

        self.fan_boost_timer = 0.0
        self.fan_boost_cd = 0.0
        self.overclock_lvl = 0
        self.cooling_lvl = 0
        self.ram_lvl = 0
        self.psu_lvl = 0

        self.boss_name: Optional[str] = None
        self.boss_timer = 0.0
        self.boss_cooldown = 18.0

        self.bsod_code = "IRQL_NOT_LESS_OR_EQUAL"
        self.bsod_culprit = "SCHEDULER.SYS"
        self.shake_timer = 0.0

        self.log_filter = "ALL"
        self.logs: List[Tuple[str, str, Tuple[int, int, int]]] = []

        self.hist_cpu: List[float] = [12.0] * 60
        self.hist_temp: List[float] = [42.0] * 60
        self.hist_ram: List[float] = [20.0] * 60
        self.hist_stab: List[float] = [100.0] * 60
        self.hist_timer = 0.0

        self.popups.clear()
        self.particles.clear()
        if hasattr(self, "secrets"):
            self.secrets.void_yeet_used = False
            self.secrets.bsod_second_chance_used = False
            self.secrets.bsod_happy = False
            self.secrets.australia_cores.clear()
            self.secrets.check_calendar_secrets()

        self.log("INFO", f"Booted {APP_TITLE} [{preset['label']}] — Ready for scheduling.", self.C["accent"])
        for _ in range(4):
            self._spawn_process()

    def log(self, level: str, message: str, color: Optional[Tuple[int, int, int]] = None) -> None:
        col = color or self.C["text"]
        stamp = f"{int(self.uptime // 60):02d}:{int(self.uptime % 60):02d}"
        self.logs.append((level, f"[{stamp}][{level}] {message}", col))
        if len(self.logs) > 120:
            self.logs = self.logs[-120:]

    def spawn_popup(self, x: float, y: float, text: str, color: Tuple[int, int, int]) -> None:
        self.popups.append(FloatingPopup(x=x, y=y, text=text, color=color))

    def spawn_particles(self, x: float, y: float, color: Tuple[int, int, int], count: int = 12) -> None:
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(45.0, 210.0)
            self.particles.append(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd,
                    color=color,
                    size=random.uniform(2.5, 5.5),
                    life=random.uniform(0.35, 0.75),
                )
            )

    def _spawn_process(self) -> None:
        if len(self.ready_queue) >= 10:
            return
        roll = random.random()
        boss_boost = 1.45 if self.boss_name else 1.0

        if roll < 0.16:
            kind = "MALWARE"
            name = random.choice(["CRYPT0_MINER", "WORM_SPAWNER", "RAT_DAEMON", "ROOTKIT_HOOK"])
            cycles = random.uniform(34.0, 56.0) * boss_boost
            ram_mb = random.uniform(450.0, 950.0)
            heat_rate = random.uniform(5.2, 8.0) * self.heat_scale
            watts = random.uniform(28.0, 42.0)
            prio = 4
            color = self.C["bad"]
        elif roll < 0.56:
            kind = "APP"
            name = random.choice(["VULKAN_SHADER", "OBS_STREAM", "DOCKER_BUILD", "NODE_BUNDLER"])
            cycles = random.uniform(28.0, 52.0) * boss_boost
            ram_mb = random.uniform(600.0, 1500.0)
            heat_rate = random.uniform(4.2, 7.2) * self.heat_scale
            watts = random.uniform(32.0, 52.0)
            prio = random.choice([2, 3])
            color = self.C["accent"]
        else:
            kind = "BG"
            name = random.choice(["TELEMETRY_SVC", "CACHE_SWEEP", "LOG_ROTATE", "INDEX_WORKER"])
            cycles = random.uniform(18.0, 34.0) * boss_boost
            ram_mb = random.uniform(220.0, 620.0)
            heat_rate = random.uniform(2.0, 3.8) * self.heat_scale
            watts = random.uniform(14.0, 25.0)
            prio = 1
            color = self.C["accent_2"]

        proc = ProcessTask(
            pid=self.next_pid,
            name=name,
            kind=kind,
            cycles_left=cycles,
            cycles_total=cycles,
            ram_mb=ram_mb,
            heat_rate=heat_rate,
            watts=watts,
            priority=prio,
            deadline=random.uniform(16.0, 28.0),
            color=color,
        )
        self.next_pid += 1
        self.ready_queue.append(proc)
        if self.selected_pid is None:
            self.selected_pid = proc.pid

    def _trigger_boss_event(self) -> None:
        events = [
            ("SHADER COMPILATION STORM", 14.0, 1.35),
            ("WINDOWS PATCH TUESDAY", 16.0, 1.25),
            ("4K BATCH EXPORT", 13.0, 1.30),
            ("TROJAN SWARM", 12.0, 1.40),
        ]
        name, dur, mult = random.choice(events)
        self.boss_name = name
        self.boss_timer = dur
        self.boss_cooldown = 28.0
        self.shake_timer = 0.25
        self.audio.play("alert")
        self.spawn_popup(SCREEN_W * 0.5, 110, f"PEAK EVENT: {name}!", self.C["warn"])
        self.log("WARN", f"Boss Workload Spike '{name}' active for {dur:.0f}s!", self.C["warn"])
        for _ in range(3):
            self._spawn_process()
            if self.ready_queue:
                self.ready_queue[-1].cycles_left *= mult
                self.ready_queue[-1].cycles_total = self.ready_queue[-1].cycles_left

    def _find_selected_or_first_proc(self) -> Optional[ProcessTask]:
        for p in self.ready_queue:
            if p.pid == self.selected_pid:
                return p
        return self.ready_queue[0] if self.ready_queue else None

    def assign_proc_to_core(self, proc: ProcessTask, core_idx: int) -> bool:
        if not (0 <= core_idx < len(self.cores)):
            return False
        if core_idx == 2 and self.secrets.core404_timer > 0.0:
            self.log("ERR", "HTTP 404: Core #3 is currently missing!", self.C["bad"])
            return False
        if proc not in self.ready_queue:
            return False
        core = self.cores[core_idx]
        if len(core.tasks) >= 2:
            self.log("WARN", f"Core #{core_idx + 1} queue full (max 2 concurrent threads).", self.C["warn"])
            return False

        # #20: Dragging malware onto antivirus_scan.exe vaporizes malware immediately
        if proc.kind == "MALWARE" and any(t.name == "antivirus_scan.exe" for t in core.tasks):
            self.ready_queue.remove(proc)
            if self.selected_pid == proc.pid:
                self.selected_pid = self.ready_queue[0].pid if self.ready_queue else None
            self.cycles += 90
            self.total_cycles_earned += 90
            self.spawn_particles(150 + core_idx * 195, 190, (220, 90, 255), 20)
            self.secrets.unlock(20, "ANTIVIRUS CHAIN VAPORIZER! +90 CYC!")
            return True

        needed_gb = proc.ram_mb / 1024.0
        free_gb = self.total_ram_gb - (self.used_ram_gb + self.fragmented_ram_gb)
        if needed_gb > free_gb:
            self.log("ERR", f"Insufficient RAM for {proc.name} ({proc.ram_mb:.0f} MB). Run Defrag [D] or kill idle tasks.", self.C["bad"])
            self.audio.play("alert")
            return False

        self.ready_queue.remove(proc)
        self.used_ram_gb += needed_gb
        core.tasks.append(proc)
        if self.selected_pid == proc.pid:
            self.selected_pid = self.ready_queue[0].pid if self.ready_queue else None
        self.audio.play("assign")
        self.spawn_popup(150 + core_idx * 195, 225, f"+{proc.name}", proc.color)
        return True

    def preempt_core_task(self, core_idx: int, task_idx: int = 0) -> None:
        """Feature 4: Context-switch preemption back into Ready Queue."""
        if not (0 <= core_idx < len(self.cores)):
            return
        core = self.cores[core_idx]
        if not core.tasks:
            return
        idx = max(0, min(len(core.tasks) - 1, task_idx))
        task = core.tasks.pop(idx)
        self.used_ram_gb = max(1.0, self.used_ram_gb - task.ram_mb / 1024.0)
        self.fragmented_ram_gb = min(self.total_ram_gb * 0.45, self.fragmented_ram_gb + (task.ram_mb / 1024.0) * 0.22)
        core.context_switch_cd = 0.55
        self.stability = max(0.0, self.stability - 1.2)
        if len(self.ready_queue) < 12:
            self.ready_queue.insert(0, task)
            self.selected_pid = task.pid
        self.audio.play("preempt")
        self.spawn_popup(150 + core_idx * 195, 250, "CONTEXT SWITCH", self.C["warn"])
        self.log("INFO", f"Preempted {task.name} from Core #{core_idx + 1} (context switch 0.55s).", self.C["warn"])

    def kill_selected_or_queued_proc(self) -> None:
        proc = self._find_selected_or_first_proc()
        if proc is None:
            return
        self.ready_queue.remove(proc)
        self.fragmented_ram_gb = min(self.total_ram_gb * 0.45, self.fragmented_ram_gb + (proc.ram_mb / 1024.0) * 0.35)
        if self.selected_pid == proc.pid:
            self.selected_pid = self.ready_queue[0].pid if self.ready_queue else None

        if proc.kind == "MALWARE":
            reward = 35
            self.cycles += reward
            self.total_cycles_earned += reward
            self.audio.play("kill")
            self.spawn_popup(1040, 240, f"MALWARE KILLED +{reward} CYC", self.C["good"])
            self.log("INFO", f"Terminated malware {proc.name} for +{reward} CYC!", self.C["good"])
        else:
            now_t = time.monotonic()
            if proc.kind == "BG":
                self.secrets.kill_timestamps = [t for t in self.secrets.kill_timestamps if now_t - t <= 5.0] + [now_t]
                if len(self.secrets.kill_timestamps) >= 10:
                    self.secrets.kill_timestamps.clear()
                    self.secrets.frenzy_timer = 15.0
                    self.secrets.unlock(23, "BLOATWARE PURGE FRENZY! 2x Score Multiplier (15s)!")

            if self.secrets.sudo_timer > 0.0:
                self.audio.play("kill")
                self.spawn_popup(1040, 240, "SUDO KILL (0% PENALTY)", self.C["good"])
                self.log("INFO", f"sudo kill -9 {proc.name} (protected stability).", self.C["good"])
            else:
                penalty = 7.5 if proc.kind == "APP" else 3.5
                self.stability = max(0.0, self.stability - penalty)
                self.audio.play("kill")
                self.spawn_popup(1040, 240, f"KILLED -{penalty:.1f}% STAB", self.C["bad"])
                self.log("WARN", f"Killed {proc.name} (-{penalty:.1f}% stability, RAM fragmented).", self.C["bad"])

    def trigger_fan_boost(self) -> None:
        if self.fan_boost_cd > 0.0:
            return
        self.fan_boost_timer = 5.0
        self.fan_boost_cd = 9.0
        self.audio.play("fan")
        self.spawn_popup(640, 175, "TURBO FAN BOOST!", self.C["accent"])
        self.log("INFO", "Fan Boost active for 5.0s (+18W draw, rapid cooling).", self.C["accent"])

    def trigger_defrag(self) -> None:
        """Feature 8: Defrag / Garbage Collect fragmented RAM."""
        if self.defrag_cd > 0.0:
            return
        reclaimed = self.fragmented_ram_gb
        self.fragmented_ram_gb = 0.0
        self.defrag_cd = 10.0
        self.audio.play("defrag")
        self.spawn_popup(1120, 190, f"DEFRAG +{reclaimed:.1f}GB", self.C["good"])
        self.log("INFO", f"RAM Defrag & GC reclaimed {reclaimed:.2f} GB of fragmented memory.", self.C["good"])

    def launch_antivirus_minigame(self) -> None:
        """Launch the secret Antivirus interceptor mini-game inside the system."""
        if self.screen_state not in ("PLAYING", "ANTIVIRUS"):
            return
        self.screen_state = "ANTIVIRUS"
        self.dragging_proc = None
        self.av_rocket_x = SCREEN_W * 0.5
        self.av_rocket_y = SCREEN_H * 0.78
        self.av_rocket_vx = 0.0
        self.av_rocket_vy = 0.0
        self.av_fire_cd = 0.0
        self.av_kills = 0
        self.av_target_kills = 5
        self.av_victory_timer = 0.0
        self.av_lasers.clear()
        self.av_enemies.clear()
        self.audio.play("upgrade")
        self.log("SEC", "Launching Antivirus interceptor... Destroy 5 purple malware nodes!", (206, 92, 255))
        for _ in range(5):
            self._spawn_av_enemy()

    def _spawn_av_enemy(self) -> None:
        """Spawn a glowing purple malware node inside the mini-game arena."""
        margin_x = 140
        ex = random.uniform(margin_x, SCREEN_W - margin_x)
        ey = random.uniform(120, SCREEN_H * 0.45)
        speed = random.uniform(95.0, 165.0)
        ang = random.uniform(0, math.tau)
        self.av_enemies.append(
            AVEnemy(
                eid=self.av_next_eid,
                x=ex,
                y=ey,
                vx=math.cos(ang) * speed,
                vy=math.sin(ang) * speed * 0.75,
                radius=21.0,
                hp=2,
            )
        )
        self.av_next_eid += 1

    def _fire_av_laser(self, aim_pos: Optional[Tuple[int, int]] = None) -> None:
        """Fire a high-energy interceptor bolt from the player's rocket."""
        if self.av_fire_cd > 0.0 or self.av_victory_timer > 0.0:
            return
        self.av_fire_cd = 0.16
        speed = 680.0
        if aim_pos is not None:
            dx = aim_pos[0] - self.av_rocket_x
            dy = aim_pos[1] - self.av_rocket_y
            dist = math.hypot(dx, dy)
            if dist > 4.0:
                vx, vy = (dx / dist) * speed, (dy / dist) * speed
            else:
                vx, vy = 0.0, -speed
        else:
            vx, vy = 0.0, -speed
        self.av_lasers.append(AVLaser(self.av_rocket_x, self.av_rocket_y - 16, vx, vy))
        self.audio.play("laser")

    def complete_antivirus_purge(self) -> None:
        """Reward the player in the main CPU game after purging 5 purple targets."""
        purged_procs = 0
        for proc in list(self.ready_queue):
            if proc.kind == "MALWARE":
                self.ready_queue.remove(proc)
                purged_procs += 1
        for core in self.cores:
            for tk in list(core.tasks):
                if tk.kind == "MALWARE":
                    core.tasks.remove(tk)
                    purged_procs += 1

        bonus_cycles = 140
        self.cycles += bonus_cycles
        self.total_cycles_earned += bonus_cycles
        self.stability = min(100.0, self.stability + 12.0)
        for core in self.cores:
            core.temp = max(self.ambient_temp, core.temp - 8.5)

        self.screen_state = "PLAYING"
        self.av_victory_timer = 0.0
        self.audio.play("chain")
        self.spawn_popup(680, 220, f"VIRUS PURGED! +{bonus_cycles} CYC", self.C["good"])
        self.log(
            "SEC",
            f"VIRUS PURGED (5/5)! Cleared {purged_procs} malware tasks, cooled cores & awarded +{bonus_cycles} CYC.",
            self.C["good"],
        )

    def exit_antivirus_early(self) -> None:
        """Safely return to the main CPU simulation without completing all 5 kills."""
        self.screen_state = "PLAYING"
        self.av_victory_timer = 0.0
        self.audio.play("preempt")
        self.log("SEC", f"Aborted Antivirus sweep ({self.av_kills}/{self.av_target_kills} purged). Returned to kernel.", self.C["warn"])

    def buy_upgrade(self, key: str) -> None:
        costs = {
            "overclock": 75 + self.overclock_lvl * 55,
            "cooling": 70 + self.cooling_lvl * 50,
            "ram": 85 + self.ram_lvl * 60,
            "psu": 80 + self.psu_lvl * 65,
        }
        cost = costs.get(key, 999)
        if self.cycles < cost:
            self.log("WARN", f"Need {cost} CYC for {key.upper()} upgrade.", self.C["warn"])
            return

        self.cycles -= cost
        self.audio.play("upgrade")
        if key == "overclock":
            self.overclock_lvl += 1
            self.spawn_popup(220, 630, f"CLOCK LVL {self.overclock_lvl}", self.C["accent"])
            self.log("INFO", f"Upgraded Core Clock multiplier to Lv.{self.overclock_lvl}.", self.C["accent"])
            if self.overclock_lvl >= 5:
                self.secrets.over9000_timer = 3.0
                self.spawn_particles(220, 320, (255, 215, 64), 26)
                self.secrets.unlock(40, "IT'S OVER 9000! MAX OVERCLOCK ACHIEVED!")
        elif key == "cooling":
            self.cooling_lvl += 1
            self.spawn_popup(450, 630, f"COOLING LVL {self.cooling_lvl}", self.C["good"])
            self.log("INFO", f"Upgraded Heatsink & Fan dissipation to Lv.{self.cooling_lvl}.", self.C["good"])
        elif key == "ram":
            self.ram_lvl += 1
            self.total_ram_gb += 8.0
            self.spawn_popup(680, 630, f"RAM {self.total_ram_gb:.0f}GB", self.C["accent_2"])
            self.log("INFO", f"Expanded physical RAM to {self.total_ram_gb:.0f} GB.", self.C["accent_2"])
        elif key == "psu":
            self.psu_lvl += 1
            self.psu_limit_watts += 150.0
            self.spawn_popup(910, 630, f"PSU {self.psu_limit_watts:.0f}W", self.C["warn"])
            self.log("INFO", f"Upgraded Power Supply limit to {self.psu_limit_watts:.0f}W.", self.C["warn"])

    def _throttle_factor(self, temp: float) -> float:
        """Feature 7: Gradual thermal throttling curve above throttle_start_temp."""
        if temp <= self.throttle_start_temp:
            return 1.0
        span = max(1.0, self.critical_temp - self.throttle_start_temp)
        ratio = min(1.0, (temp - self.throttle_start_temp) / span)
        return max(0.30, 1.0 - 0.65 * (ratio ** 1.15))

    @property
    def total_watts(self) -> float:
        base_board = 45.0
        fan_w = 18.0 if self.fan_boost_timer > 0.0 else 4.0
        oc_w = self.overclock_lvl * 14.0
        return base_board + fan_w + oc_w + sum(c.watts for c in self.cores)

    @property
    def max_core_temp(self) -> float:
        return max((c.temp for c in self.cores), default=self.ambient_temp)

    @property
    def avg_core_temp(self) -> float:
        if not self.cores:
            return self.ambient_temp
        return sum(c.temp for c in self.cores) / len(self.cores)

    @property
    def avg_cpu_load(self) -> float:
        if not self.cores:
            return 0.0
        return sum(c.load_pct for c in self.cores) / len(self.cores)

    def _trigger_bsod(self, stop_code: str, culprit: str) -> None:
        self.bsod_code = stop_code
        self.bsod_culprit = culprit
        self.screen_state = "BSOD"
        self.audio.sync_ambience(False)
        self.audio.play("alert")
        self.meta["best_score"] = max(int(self.meta.get("best_score", 0)), self.total_cycles_earned + self.completed_count * 25)
        self.meta["best_uptime"] = max(float(self.meta.get("best_uptime", 0.0)), self.uptime)
        self.meta["total_completed"] = int(self.meta.get("total_completed", 0)) + self.completed_count
        self._save_meta()

    def update(self, dt: float) -> None:
        self.poll_timer += dt
        if self.poll_timer >= 1.0:
            self.poll_timer -= 1.0
            snap = self.updater.snapshot()
            if snap["status"] not in ("CHECKING", "DOWNLOADING", "DEGRADING", "READY_RESTART"):
                self.updater.check_async(show_overlay=False)
            if snap["status"] == "AVAILABLE" and snap["remote_version"] != self.last_logged_update_ver:
                self.last_logged_update_ver = str(snap["remote_version"])
                self.log("INFO", f"new version detected, auto-update? (v{snap['remote_version']})", self.C["accent"])

        for pop in list(self.popups):
            pop.y -= 28.0 * dt
            pop.life -= dt
            if pop.life <= 0:
                self.popups.remove(pop)
        self.popups.clear()
        self.particles.clear()
        self.secrets.update(dt)

        if self.secrets.taskmgr_open or self.secrets.wirecut_open:
            return

        if self.screen_state == "BOOT":
            self.audio.sync_ambience(False)
            self.boot_timer += dt
            target_lines = min(len(self.boot_steps), int(self.boot_timer / 0.34) + 1)
            if target_lines > self.boot_lines_shown:
                self.boot_lines_shown = target_lines
                self.audio.play("boot")
            if self.boot_timer >= 2.4:
                self.screen_state = "TITLE"
            return

        if self.screen_state == "ANTIVIRUS":
            self.audio.sync_ambience(True)
            self._update_antivirus_minigame(dt)
            return

        if self.screen_state != "PLAYING":
            self.audio.sync_ambience(False)
            return

        self.audio.sync_ambience(True)
        self.uptime += dt
        self.fan_boost_timer = max(0.0, self.fan_boost_timer - dt)
        self.fan_boost_cd = max(0.0, self.fan_boost_cd - dt)
        self.defrag_cd = max(0.0, self.defrag_cd - dt)
        self.shake_timer = max(0.0, self.shake_timer - dt)

        # Spawn & boss timers
        self.spawn_timer -= dt
        if self.spawn_timer <= 0.0:
            self._spawn_process()
            self.spawn_timer = max(0.45, self.spawn_interval * (0.85 if self.boss_name else 1.0))

        if self.boss_name:
            self.boss_timer -= dt
            if self.boss_timer <= 0.0:
                self.log("INFO", f"Peak workload '{self.boss_name}' cleared.", self.C["good"])
                self.boss_name = None
        else:
            self.boss_cooldown -= dt
            if self.boss_cooldown <= 0.0:
                self._trigger_boss_event()

        # Queue deadlines
        for proc in list(self.ready_queue):
            proc.deadline -= dt
            if proc.deadline <= 0.0:
                self.ready_queue.remove(proc)
                if self.selected_pid == proc.pid:
                    self.selected_pid = self.ready_queue[0].pid if self.ready_queue else None
                dmg = 6.5 if proc.kind == "APP" else (4.0 if proc.kind == "MALWARE" else 2.5)
                self.stability = max(0.0, self.stability - dmg)
                self.spawn_popup(1040, 210, f"SLA MISS -{dmg:.1f}%", self.C["bad"])
                self.log("WARN", f"Deadline missed for {proc.name} (-{dmg:.1f}% stability).", self.C["bad"])

        # Passive drift of fragmented RAM
        self.fragmented_ram_gb = min(self.total_ram_gb * 0.45, self.fragmented_ram_gb + 0.035 * dt)

        # Core simulation
        clock_mult = 1.0 + 0.16 * self.overclock_lvl
        if self.secrets.overvolt_timer > 0.0:
            clock_mult *= 2.0
        if self.secrets.coffee_timer > 8.0:
            clock_mult *= 1.25
        elif self.secrets.coffee_timer > 0.0:
            clock_mult *= 0.72
        first_names = [c.tasks[0].name for c in self.cores[:4] if c.tasks]
        if len(first_names) == 4 and len(set(first_names)) == 1:
            clock_mult *= 1.5

        turbo_bonus = 11.0 if self.secrets.turbo_locked else 0.0
        cool_rate = (3.2 + 1.35 * self.cooling_lvl + (8.5 if self.fan_boost_timer > 0.0 else 0.0) + turbo_bonus) * self.secrets.bios_fan_curve

        for idx, core in enumerate(self.cores):
            if idx == 2 and self.secrets.core404_timer > 0.0:
                continue
            core.context_switch_cd = max(0.0, core.context_switch_cd - dt)
            throttle = self._throttle_factor(core.temp)
            core_speed = clock_mult * (2.0 if (idx == 2 and self.secrets.core404_buff_timer > 0.0) else 1.0)

            if core.context_switch_cd > 0.0 or not core.tasks:
                core.load_pct = max(0.0, core.load_pct - 45.0 * dt)
                core.watts = 5.5 + (core.temp - self.ambient_temp) * 0.12
            else:
                share = 1.0 / len(core.tasks)
                core.load_pct = min(100.0, len(core.tasks) * 52.0 * throttle)
                core.watts = (8.0 + sum(t.watts * share for t in core.tasks) * (1.0 + 0.12 * self.overclock_lvl)) * (self.secrets.bios_voltage / 1.25)

                for tk in list(core.tasks):
                    work_done = 14.5 * core_speed * throttle * share * dt
                    tk.cycles_left -= work_done
                    heat_mult = 2.0 if self.secrets.overvolt_timer > 0.0 else (0.7 if self.secrets.potato_mode else 1.0)
                    core.temp += tk.heat_rate * heat_mult * share * dt

                    if tk.kind == "MALWARE":
                        self.stability = max(0.0, self.stability - 1.15 * share * dt)

                    if tk.cycles_left <= 0.0:
                        core.tasks.remove(tk)
                        self.used_ram_gb = max(1.0, self.used_ram_gb - tk.ram_mb / 1024.0)
                        self.completed_count += 1
                        frenzy_m = 2.0 if self.secrets.frenzy_timer > 0.0 else 1.0
                        earned = int((22 + tk.priority * 8) * self.score_mult * frenzy_m)
                        self.cycles += earned
                        self.total_cycles_earned += earned
                        self.stability = min(100.0, self.stability + 1.4)
                        self.audio.play("done")
                        cx = 150 + idx * 195
                        cy = 220
                        self.spawn_popup(cx, cy, f"+{earned} CYC", self.C["good"])
                        self.spawn_particles(cx, cy, self.C["good"], 10)

                        # Feature 5: Parent/child dependency chain
                        if tk.child_name and len(self.ready_queue) < 12:
                            child = ProcessTask(
                                pid=self.next_pid,
                                name=tk.child_name,
                                kind=tk.child_kind,
                                cycles_left=24.0,
                                cycles_total=24.0,
                                ram_mb=540.0,
                                heat_rate=4.5 * self.heat_scale,
                                watts=26.0,
                                priority=3,
                                deadline=22.0,
                                color=self.C["good"],
                            )
                            self.next_pid += 1
                            self.ready_queue.append(child)
                            self.audio.play("chain")
                            self.log("INFO", f"Chain unlocked child process {child.name}!", self.C["good"])

            # Passive heat dissipation toward ambient
            if core.temp > self.ambient_temp:
                core.temp = max(self.ambient_temp, core.temp - cool_rate * 0.25 * dt)

            if core.temp >= self.critical_temp:
                self._trigger_bsod("THERMAL_SHUTDOWN", f"CORE_{idx}_THERMAL_TRIP")
                return

        # PSU wattage check
        if self.total_watts > self.psu_limit_watts:
            over_w = self.total_watts - self.psu_limit_watts
            self.stability = max(0.0, self.stability - (over_w * 0.14) * dt)
            self.shake_timer = max(self.shake_timer, 0.05)

        if self.stability <= 0.0:
            self._trigger_bsod("IRQL_NOT_LESS_OR_EQUAL", "KERNEL_STABILITY_ZERO")
            return

        # Sparkline telemetry sampling every 0.5s
        self.hist_timer += dt
        if self.hist_timer >= 0.5:
            self.hist_timer -= 0.5
            self.hist_cpu.append(self.avg_cpu_load)
            self.hist_temp.append(self.max_core_temp)
            ram_pct = min(100.0, ((self.used_ram_gb + self.fragmented_ram_gb) / max(1.0, self.total_ram_gb)) * 100.0)
            self.hist_ram.append(ram_pct)
            self.hist_stab.append(self.stability)
            for arr in (self.hist_cpu, self.hist_temp, self.hist_ram, self.hist_stab):
                if len(arr) > 60:
                    arr.pop(0)

    def _update_antivirus_minigame(self, dt: float) -> None:
        """Step rocket movement, lasers, and purple malware targets."""
        self.av_fire_cd = max(0.0, self.av_fire_cd - dt)
        self.shake_timer = max(0.0, self.shake_timer - dt)

        if self.av_victory_timer > 0.0:
            self.av_victory_timer -= dt
            if self.av_victory_timer <= 0.0:
                self.complete_antivirus_purge()
            return

        keys = pygame.key.get_pressed()
        ax = 0.0
        ay = 0.0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            ax -= 1.0
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            ax += 1.0
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            ay -= 1.0
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            ay += 1.0

        if ax != 0.0 and ay != 0.0:
            inv = 1.0 / math.sqrt(2.0)
            ax *= inv
            ay *= inv

        accel = 1350.0
        damping = math.exp(-7.5 * dt)
        self.av_rocket_vx = (self.av_rocket_vx + ax * accel * dt) * damping
        self.av_rocket_vy = (self.av_rocket_vy + ay * accel * dt) * damping
        self.av_rocket_x = max(44.0, min(SCREEN_W - 44.0, self.av_rocket_x + self.av_rocket_vx * dt))
        self.av_rocket_y = max(92.0, min(SCREEN_H - 46.0, self.av_rocket_y + self.av_rocket_vy * dt))

        if keys[pygame.K_SPACE]:
            self._fire_av_laser()

        arena_top = 64.0
        arena_bottom = SCREEN_H - 16.0
        for lz in list(self.av_lasers):
            lz.x += lz.vx * dt
            lz.y += lz.vy * dt
            lz.life -= dt
            if lz.life <= 0.0 or lz.x < 10 or lz.x > SCREEN_W - 10 or lz.y < arena_top or lz.y > arena_bottom:
                self.av_lasers.remove(lz)
                continue

            for en in list(self.av_enemies):
                if math.hypot(lz.x - en.x, lz.y - en.y) <= en.radius + 7.0:
                    if lz in self.av_lasers:
                        self.av_lasers.remove(lz)
                    en.hp -= 1
                    en.hit_flash = 0.14
                    self.spawn_particles(lz.x, lz.y, (226, 78, 245), 6)
                    if en.hp <= 0:
                        self.av_enemies.remove(en)
                        self.av_kills += 1
                        self.shake_timer = 0.14
                        self.audio.play("boom")
                        self.spawn_particles(en.x, en.y, (195, 76, 255), 18)
                        self.spawn_popup(en.x, en.y - 10, f"PURGED {self.av_kills}/{self.av_target_kills}!", (224, 130, 255))
                        if self.av_kills >= self.av_target_kills:
                            self.av_victory_timer = 1.6
                        else:
                            self._spawn_av_enemy()
                    break

        for en in self.av_enemies:
            en.hit_flash = max(0.0, en.hit_flash - dt)
            en.phase += 4.2 * dt
            en.x += (en.vx + math.cos(en.phase) * 32.0) * dt
            en.y += (en.vy + math.sin(en.phase * 0.8) * 28.0) * dt

            if en.x < 56.0:
                en.x = 56.0
                en.vx = abs(en.vx)
            elif en.x > SCREEN_W - 56.0:
                en.x = SCREEN_W - 56.0
                en.vx = -abs(en.vx)

            if en.y < 104.0:
                en.y = 104.0
                en.vy = abs(en.vy)
            elif en.y > SCREEN_H * 0.56:
                en.y = SCREEN_H * 0.56
                en.vy = -abs(en.vy)

    # ==========================================================================
    # COORDINATE MAPPING & RENDERING
    # ==========================================================================
    def window_to_canvas(self, win_pos: Tuple[int, int]) -> Tuple[int, int]:
        sw, sh = self.screen.get_size()
        if sw <= 0 or sh <= 0:
            return (0, 0)
        return (int(win_pos[0] * SCREEN_W / sw), int(win_pos[1] * SCREEN_H / sh))

    def render(self) -> None:
        self.ui_rects.clear()
        self.tooltip_lines.clear()
        mpos = self.window_to_canvas(pygame.mouse.get_pos())

        canvas = pygame.Surface((SCREEN_W, SCREEN_H))
        if self.screen_state == "BOOT":
            self.render_boot(canvas)
        elif self.screen_state == "TITLE":
            self.render_title(canvas, mpos)
        elif self.screen_state == "ANTIVIRUS":
            self.render_antivirus_minigame(canvas, mpos)
        elif self.screen_state == "BSOD":
            self.render_bsod(canvas)
        else:
            self.render_gameplay(canvas, mpos)
            if self.screen_state == "PAUSED":
                self.render_pause_overlay(canvas, mpos)

        if self.updater.snapshot()["overlay_open"]:
            self.render_updater_overlay(canvas, mpos)

        self.render_secrets_overlay(canvas, mpos)

        if self.tooltip_lines and not self.updater.snapshot()["overlay_open"]:
            self.render_tooltip(canvas, mpos)

        ox, oy = 0, 0
        if self.shake_timer > 0.0 and self.meta.get("screen_shake", True):
            ox = random.randint(-4, 4)
            oy = random.randint(-4, 4)

        self.screen.fill(self.C["bg"])
        sw, sh = self.screen.get_size()
        scaled = pygame.transform.smoothscale(canvas, (sw, sh))
        self.screen.blit(scaled, (ox, oy))
        pygame.display.flip()

    def render_boot(self, surf: pygame.Surface) -> None:
        surf.fill((6, 9, 14))
        surf.blit(self.font_xl.render(APP_TITLE, True, self.C["accent"]), (64, 56))
        y = 135
        for line in self.boot_steps[: self.boot_lines_shown]:
            surf.blit(self.font_lg.render(line, True, self.C["good"]), (64, y))
            y += 42
        skip_r = pygame.Rect(SCREEN_W - 220, SCREEN_H - 64, 168, 36)
        self.ui_rects["skip_boot"] = skip_r
        pygame.draw.rect(surf, self.C["panel"], skip_r, border_radius=6)
        pygame.draw.rect(surf, self.C["border"], skip_r, width=1, border_radius=6)
        st = self.font_sm.render("SKIP POST [CLICK]", True, self.C["muted"])
        surf.blit(st, st.get_rect(center=skip_r.center))

    def render_title(self, surf: pygame.Surface, mpos: Tuple[int, int]) -> None:
        surf.fill(self.C["bg"])
        logo_r = pygame.Rect(64, 44, 520, 38)
        self.ui_rects["cpu_logo"] = logo_r
        surf.blit(self.font_xl.render(APP_TITLE, True, self.C["accent"]), (64, 48))

        ver_r = pygame.Rect(64, 86, 160, 22)
        self.ui_rects["version_label"] = ver_r
        surf.blit(
            self.font_md.render(f"Version {APP_VERSION} // Multi-Core Scheduler, Thermal Curves & Auto-Updater", True, self.C["muted"]),
            (64, 88),
        )
        if self.meta.get("architect_badge"):
            surf.blit(self.font_md.render("[CPU ARCHITECT 50/50]", True, (255, 215, 64)), (610, 54))
        surf.blit(
            self.font_xs.render(f"Secrets Discovered: {len(self.secrets.unlocked)} / 50", True, (255, 215, 64)),
            (664, 586),
        )

        # Difficulty preset cards
        surf.blit(self.font_lg.render("SELECT WORKLOAD DIFFICULTY", True, self.C["text"]), (64, 136))
        keys = list(DIFFICULTY_PRESETS.keys())
        for idx, dkey in enumerate(keys):
            preset = DIFFICULTY_PRESETS[dkey]
            r = pygame.Rect(64 + idx * 290, 174, 272, 92)
            self.ui_rects[f"diff_{dkey}"] = r
            active = dkey == self.meta.get("difficulty", "WORKSTATION")
            pygame.draw.rect(surf, self.C["panel_alt"] if active else self.C["panel"], r, border_radius=8)
            pygame.draw.rect(surf, self.C["accent"] if active else self.C["border"], r, width=2 if active else 1, border_radius=8)
            surf.blit(self.font_md.render(str(preset["label"]), True, self.C["accent"] if active else self.C["text"]), (r.x + 14, r.y + 14))
            surf.blit(self.font_xs.render(f"PSU: {preset['psu_watts']:.0f}W  |  Heat x{preset['heat_scale']}", True, self.C["muted"]), (r.x + 14, r.y + 44))
            surf.blit(self.font_xs.render(f"Score Mult: {preset['score_mult']:.2f}x", True, self.C["good"]), (r.x + 14, r.y + 64))

        # Theme switcher
        surf.blit(self.font_lg.render("UI COLOR THEME", True, self.C["text"]), (64, 294))
        t_keys = list(THEMES.keys())
        for idx, tkey in enumerate(t_keys):
            r = pygame.Rect(64 + idx * 215, 332, 198, 42)
            self.ui_rects[f"theme_{tkey}"] = r
            active = self.meta.get("theme") == tkey
            pygame.draw.rect(surf, self.C["panel_alt"] if active else self.C["panel"], r, border_radius=6)
            pygame.draw.rect(surf, self.C["accent"] if active else self.C["border"], r, width=2 if active else 1, border_radius=6)
            tt = self.font_sm.render(tkey, True, self.C["text"])
            surf.blit(tt, tt.get_rect(center=r.center))

        # Meta stats panel
        stats_box = pygame.Rect(64, 404, 540, 128)
        pygame.draw.rect(surf, self.C["panel"], stats_box, border_radius=8)
        pygame.draw.rect(surf, self.C["border"], stats_box, width=1, border_radius=8)
        surf.blit(self.font_md.render("PERSISTENT TELEMETRY RECORDS", True, self.C["accent_2"]), (82, 418))
        surf.blit(self.font_sm.render(f"Best Score: {self.meta.get('best_score', 0)} CYC", True, self.C["text"]), (82, 450))
        surf.blit(self.font_sm.render(f"Longest Uptime: {float(self.meta.get('best_uptime', 0.0)):.1f}s", True, self.C["text"]), (82, 476))
        surf.blit(self.font_sm.render(f"Total Tasks Completed: {self.meta.get('total_completed', 0)}", True, self.C["text"]), (82, 502))

        start_btn = pygame.Rect(64, 566, 300, 56)
        upd_btn = pygame.Rect(384, 566, 260, 56)
        self.ui_rects["start_game"] = start_btn
        self.ui_rects["check_updates"] = upd_btn

        pygame.draw.rect(surf, self.C["accent"], start_btn, border_radius=8)
        st = self.font_lg.render("LAUNCH SIMULATION", True, (10, 14, 22))
        surf.blit(st, st.get_rect(center=start_btn.center))

        pygame.draw.rect(surf, self.C["panel_alt"], upd_btn, border_radius=8)
        pygame.draw.rect(surf, self.C["accent_2"], upd_btn, width=2, border_radius=8)
        ut = self.font_md.render("CHECK FOR UPDATES", True, self.C["text"])
        surf.blit(ut, ut.get_rect(center=upd_btn.center))

    def render_gameplay(self, surf: pygame.Surface, mpos: Tuple[int, int]) -> None:
        surf.fill(self.C["bg"])

        # Top HUD bar
        top_r = pygame.Rect(14, 10, SCREEN_W - 28, 46)
        pygame.draw.rect(surf, self.C["panel"], top_r, border_radius=6)
        pygame.draw.rect(surf, self.C["border"], top_r, width=1, border_radius=6)

        surf.blit(self.font_lg.render(f"CYC: {self.cycles}", True, self.C["good"]), (26, 22))
        stab_col = self.C["good"] if self.stability > 55 else (self.C["warn"] if self.stability > 28 else self.C["bad"])
        surf.blit(self.font_md.render(f"STAB: {self.stability:.1f}%", True, stab_col), (165, 24))
        psu_col = self.C["bad"] if self.total_watts > self.psu_limit_watts else self.C["text"]
        psu_r = pygame.Rect(318, 18, 175, 28)
        self.ui_rects["psu_readout"] = psu_r
        surf.blit(self.font_md.render(f"PSU: {self.total_watts:.0f}/{self.psu_limit_watts:.0f}W", True, psu_col), (320, 24))
        if self.total_watts > self.psu_limit_watts:
            wire_r = pygame.Rect(488, 18, 22, 26)
            self.ui_rects["sparking_wire"] = wire_r
            pygame.draw.line(surf, (255, 64, 64), (wire_r.x + 3, wire_r.y + 4), (wire_r.right - 3, wire_r.bottom - 4), 3)

        ram_used = self.used_ram_gb + self.fragmented_ram_gb
        ram_r = pygame.Rect(512, 18, 170, 28)
        self.ui_rects["ram_bar"] = ram_r
        surf.blit(self.font_md.render(f"RAM: {ram_used:.1f}/{self.total_ram_gb:.0f}GB", True, self.C["accent_2"]), (515, 24))

        temp_r = pygame.Rect(688, 18, 130, 28)
        self.ui_rects["temp_readout"] = temp_r
        surf.blit(self.font_sm.render(f"PKG:{self.max_core_temp:.1f}°C", True, self.C["warn"]), (692, 25))
        if self.secrets.temp_clicks >= 10:
            ln2_r = pygame.Rect(822, 17, 74, 28)
            self.ui_rects["ln2_dump"] = ln2_r
            pygame.draw.rect(surf, (22, 62, 92), ln2_r, border_radius=4)
            surf.blit(self.font_xs.render("LN2 DUMP", True, (150, 235, 255)), (ln2_r.x + 8, ln2_r.y + 8))

        if self.boss_name and self.secrets.temp_clicks < 10:
            surf.blit(self.font_sm.render(f"BOSS: {self.boss_name} ({self.boss_timer:.1f}s)", True, self.C["warn"]), (824, 25))

        if self.meta.get("show_fps", True):
            surf.blit(self.font_xs.render(f"{int(self.clock.get_fps())} FPS", True, self.C["muted"]), (1085, 26))

        av_r = pygame.Rect(1142, 18, 56, 28)
        self.ui_rects["secret_antivirus"] = av_r
        pygame.draw.rect(surf, (28, 16, 42), av_r, border_radius=5)
        pygame.draw.rect(surf, (138, 68, 212), av_r, width=1, border_radius=5)
        surf.blit(self.font_xs.render("AV_SCAN", True, (194, 126, 255)), (av_r.x + 6, av_r.y + 8))

        pause_r = pygame.Rect(1204, 18, 52, 28)
        self.ui_rects["pause_btn"] = pause_r
        pygame.draw.rect(surf, self.C["panel_alt"], pause_r, border_radius=5)
        pygame.draw.rect(surf, self.C["border"], pause_r, width=1, border_radius=5)
        surf.blit(self.font_xs.render("PAUSE", True, self.C["text"]), (pause_r.x + 9, pause_r.y + 8))

        # 4 CPU Cores (supports Mirror Mode #43 and Phantom Core #48)
        core_base_x = 468 if self.secrets.mirror_mode else 14
        core_w = 152 if len(self.cores) > 4 else 192
        core_step = 160 if len(self.cores) > 4 else 202
        for i, core in enumerate(self.cores):
            if i == 2 and self.secrets.core404_timer > 0.0:
                cr = pygame.Rect(core_base_x + i * core_step, 68, core_w, 232)
                pygame.draw.rect(surf, self.C["bg"], cr, border_radius=6)
                pygame.draw.rect(surf, self.C["bad"], cr, width=1, border_radius=6)
                surf.blit(self.font_md.render("404 NOT FOUND", True, self.C["bad"]), (cr.x + 14, cr.y + 95))
                continue

            cr = pygame.Rect(core_base_x + i * core_step, 68, core_w, 232)
            self.ui_rects[f"core_{i}"] = cr
            is_gold = (
                len([c.tasks[0].name for c in self.cores[:4] if c.tasks]) == 4
                and len({c.tasks[0].name for c in self.cores[:4] if c.tasks}) == 1
            )
            rgb_col = pygame.Color(0)
            rgb_col.hsva = ((self.uptime * 120 + i * 45) % 360, 85, 100, 100)
            t_col = (
                (255, 215, 64)
                if is_gold
                else (
                    (rgb_col.r, rgb_col.g, rgb_col.b)
                    if self.secrets.rgb_mode
                    else (self.C["bad"] if core.temp >= self.throttle_start_temp else (self.C["warn"] if core.temp >= 68 else self.C["good"]))
                )
            )
            pygame.draw.rect(surf, self.C["panel"], cr, border_radius=0 if self.secrets.win95_mode else 6)
            pygame.draw.rect(
                surf,
                t_col if (core.temp >= self.throttle_start_temp or is_gold or self.secrets.rgb_mode) else self.C["border"],
                cr,
                width=2 if (core.temp >= self.throttle_start_temp or is_gold or self.secrets.rgb_mode) else 1,
                border_radius=0 if self.secrets.win95_mode else 6,
            )

            # #35: SOS Morse code LED on Core 0 when stability < 15%
            if i == 0 and self.stability < 15.0:
                sos_on = int(self.uptime * 6) % 2 == 0
                pygame.draw.circle(surf, (255, 50, 50) if sos_on else (70, 20, 20), (cr.right - 14, cr.y + 16), 5)

            lbl_y = cr.bottom - 26 if i in self.secrets.australia_cores else cr.y + 10
            surf.blit(self.font_md.render(f"CORE #{i + 1}", True, self.C["accent"]), (cr.x + 12, lbl_y))
            surf.blit(self.font_sm.render(f"{core.temp:.1f}°C  {core.watts:.0f}W", True, t_col), (cr.x + 12, cr.y + 34))
            thr = self._throttle_factor(core.temp)
            if thr < 0.99:
                surf.blit(self.font_xs.render(f"THROTTLED {int(thr*100)}%", True, self.C["warn"]), (cr.x + 12, cr.y + 54))

            ty = cr.y + 78
            if core.context_switch_cd > 0:
                surf.blit(self.font_xs.render(f"Ctx Switch ({core.context_switch_cd:.2f}s)", True, self.C["warn"]), (cr.x + 12, ty))
            elif not core.tasks:
                surf.blit(self.font_xs.render("IDLE — Drop or [1-4]", True, self.C["muted"]), (cr.x + 12, ty))
            else:
                for tk in core.tasks:
                    pygame.draw.rect(surf, self.C["panel_alt"], (cr.x + 10, ty, cr.w - 20, 56), border_radius=4)
                    surf.blit(self.font_xs.render(f"{tk.name} (P{tk.priority})", True, tk.color), (cr.x + 16, ty + 6))
                    bar_w = cr.w - 32
                    pygame.draw.rect(surf, self.C["bg"], (cr.x + 16, ty + 28, bar_w, 8), border_radius=3)
                    fill_w = int(bar_w * tk.progress)
                    if self.secrets.nyan_timer > 0.0 and fill_w > 0:
                        for seg in range(0, fill_w, 6):
                            nc = pygame.Color(0)
                            nc.hsva = ((seg * 8 + self.uptime * 300) % 360, 90, 100, 100)
                            pygame.draw.rect(surf, (nc.r, nc.g, nc.b), (cr.x + 16 + seg, ty + 28, min(6, fill_w - seg), 8))
                    else:
                        pygame.draw.rect(surf, tk.color, (cr.x + 16, ty + 28, fill_w, 8), border_radius=3)
                    surf.blit(self.font_xs.render("R-Click: Preempt", True, self.C["muted"]), (cr.x + 16, ty + 40))
                    ty += 64

            # #3: Purple lightning arcs during overvolt
            if self.secrets.overvolt_timer > 0.0:
                lx1 = cr.x + random.randint(12, cr.w - 12)
                lx2 = cr.x + random.randint(12, cr.w - 12)
                pygame.draw.line(surf, (205, 110, 255), (lx1, cr.y + 8), (lx2, cr.bottom - 8), 2)

            if cr.collidepoint(mpos):
                self.tooltip_lines = [
                    f"Core #{i + 1} | Temp: {core.temp:.1f}°C | Load: {core.load_pct:.0f}%",
                    f"Power: {core.watts:.1f}W | Clock Scale: {int(thr * 100)}%",
                    "Left-Click: Assign selected | Right-Click: Preempt task",
                ]

        # Gap next to Core 3 for Phantom Core #48
        if len(self.cores) == 4 and not self.secrets.mirror_mode:
            self.ui_rects["phantom_gap"] = pygame.Rect(806, 68, 16, 232)

        # Ready Queue panel (supports Mirror Mode #43 & Gravity Stack #42)
        q_x = 14 if self.secrets.mirror_mode else 822
        q_rect = pygame.Rect(q_x, 68, 444, 344)
        pygame.draw.rect(surf, self.C["panel"], q_rect, border_radius=0 if self.secrets.win95_mode else 6)
        pygame.draw.rect(surf, self.C["border"], q_rect, width=1, border_radius=0 if self.secrets.win95_mode else 6)
        surf.blit(self.font_md.render(f"READY QUEUE ({len(self.ready_queue)}/10)", True, self.C["text"]), (q_x + 14, 80))

        visible_procs = self.ready_queue[:7]
        qy = (q_rect.bottom - 14 - len(visible_procs) * 41) if self.secrets.gravity_mode else 108
        for proc in visible_procs:
            pr = pygame.Rect(q_x + 12, qy, 420, 36)
            self.ui_rects[f"qproc_{proc.pid}"] = pr
            sel = proc.pid == self.selected_pid
            pygame.draw.rect(surf, self.C["panel_alt"] if sel else self.C["bg"], pr, border_radius=4)
            pygame.draw.rect(surf, self.C["accent"] if sel else proc.color, pr, width=2 if sel else 1, border_radius=4)
            chain_tag = " [CHAIN]" if proc.child_name else ""
            surf.blit(
                self.font_xs.render(f"P{proc.priority} {proc.name}{chain_tag} ({proc.ram_mb:.0f}MB) {proc.deadline:.0f}s", True, proc.color),
                (pr.x + 8, pr.y + 11),
            )
            if pr.collidepoint(mpos):
                self.tooltip_lines = [
                    f"{proc.name} [{proc.kind}] PID #{proc.pid} | Priority {proc.priority}",
                    f"Cycles Left: {proc.cycles_left:.1f} | RAM: {proc.ram_mb:.0f} MB | Heat: +{proc.heat_rate:.1f}/s",
                    f"Power: {proc.watts:.0f}W | SLA Deadline: {proc.deadline:.1f}s",
                    "Drag to Core or press 1-4 to run; K to kill",
                ]
            qy += 41

        # Action & Upgrade buttons (including #32 TURBO button after 50 completions)
        act_specs = [
            ("fan_boost", f"FAN BOOST [SPACE] ({self.fan_boost_cd:.1f}s)" if self.fan_boost_cd > 0 else "FAN BOOST [SPACE]", q_x, 422, 216),
            ("defrag_btn", f"DEFRAG [D] ({self.defrag_cd:.1f}s)" if self.defrag_cd > 0 else f"DEFRAG [D] ({self.fragmented_ram_gb:.1f}GB)", q_x + 228, 422, 216),
            ("kill_btn", "KILL TASK [K]", q_x, 464, 310 if self.completed_count >= 50 else 444),
        ]
        if self.completed_count >= 50:
            act_specs.append(("turbo_btn", "TURBO 100% [ON]" if self.secrets.turbo_locked else "TURBO FAN", q_x + 318, 464, 126))
        for key, label, ax, ay, aw in act_specs:
            r = pygame.Rect(ax, ay, aw, 34)
            self.ui_rects[key] = r
            pygame.draw.rect(surf, self.C["panel_alt"], r, border_radius=5)
            pygame.draw.rect(surf, self.C["border"], r, width=1, border_radius=5)
            lt = self.font_xs.render(label, True, self.C["text"])
            surf.blit(lt, lt.get_rect(center=r.center))

        # Hardware upgrade bar under cores
        up_specs = [
            ("up_overclock", f"CLOCK Lv.{self.overclock_lvl} ({75 + self.overclock_lvl * 55}c)", 14),
            ("up_cooling", f"COOL Lv.{self.cooling_lvl} ({70 + self.cooling_lvl * 50}c)", 216),
            ("up_ram", f"RAM Lv.{self.ram_lvl} ({85 + self.ram_lvl * 60}c)", 418),
            ("up_psu", f"PSU Lv.{self.psu_lvl} ({80 + self.psu_lvl * 65}c)", 620),
        ]
        for key, label, ux in up_specs:
            ur = pygame.Rect(ux, 310, 188, 36)
            self.ui_rects[key] = ur
            pygame.draw.rect(surf, self.C["panel"], ur, border_radius=5)
            pygame.draw.rect(surf, self.C["border"], ur, width=1, border_radius=5)
            ut = self.font_xs.render(label, True, self.C["accent"])
            surf.blit(ut, ut.get_rect(center=ur.center))

        # Sparklines panel (or #15 Telemetry Mini-Pong)
        g_panel = pygame.Rect(14, 356, 794, 152)
        pygame.draw.rect(surf, self.C["panel"], g_panel, border_radius=6)
        pygame.draw.rect(surf, self.C["border"], g_panel, width=1, border_radius=6)
        if self.secrets.pong_active:
            pygame.draw.rect(surf, (8, 12, 18), g_panel.inflate(-16, -16), border_radius=4)
            inner = g_panel.inflate(-28, -28)
            p1_y = inner.y + int(self.secrets.pong_pad_y * inner.h) - 22
            p2_y = inner.y + int(self.secrets.pong_ai_y * inner.h) - 22
            bx = inner.x + int(self.secrets.pong_ball_x * inner.w)
            by = inner.y + int(self.secrets.pong_ball_y * inner.h)
            pygame.draw.rect(surf, self.C["accent"], (inner.x + 12, p1_y, 8, 44))
            pygame.draw.rect(surf, self.C["warn"], (inner.right - 20, p2_y, 8, 44))
            pygame.draw.circle(surf, self.C["good"], (bx, by), 6)
            surf.blit(self.font_sm.render(f"TELEMETRY PONG // SCORE: {self.secrets.pong_score} (+10 CYC/HIT)", True, self.C["text"]), (inner.x + 220, inner.y + 6))
        else:
            self._draw_sparkline(surf, pygame.Rect(28, 372, 180, 120), self.hist_cpu, 100.0, "CPU %", self.C["accent"])
            self._draw_sparkline(surf, pygame.Rect(222, 372, 180, 120), self.hist_temp, 110.0, "MAX °C", self.C["bad"])
            self._draw_sparkline(surf, pygame.Rect(416, 372, 180, 120), self.hist_ram, 100.0, "RAM %", self.C["accent_2"])
            self._draw_sparkline(surf, pygame.Rect(610, 372, 184, 120), self.hist_stab, 100.0, "STAB %", self.C["good"])

        # Event Log panel (or #29 BIOS_DUMP Audio Visualizer)
        l_panel = pygame.Rect(14, 518, SCREEN_W - 28, 228)
        pygame.draw.rect(surf, self.C["panel"], l_panel, border_radius=6)
        pygame.draw.rect(surf, self.C["border"], l_panel, width=1, border_radius=6)
        surf.blit(self.font_md.render("SYSTEM EVENT LOG", True, self.C["text"]), (28, 528))

        ping_r = pygame.Rect(540, 525, 56, 22)
        self.ui_rects["log_ping"] = ping_r
        pygame.draw.rect(surf, self.C["panel_alt"], ping_r, border_radius=4)
        surf.blit(self.font_xs.render("PING", True, self.C["good"]), (ping_r.x + 13, ping_r.y + 4))

        for idx, flt in enumerate(["ALL", "INFO", "WARN", "ERR", "SEC"]):
            fr = pygame.Rect(220 + idx * 60, 525, 54, 22)
            self.ui_rects[f"logflt_{flt}"] = fr
            act = self.log_filter == flt
            pygame.draw.rect(surf, self.C["accent"] if act else self.C["panel_alt"], fr, border_radius=4)
            ft = self.font_xs.render(flt, True, (10, 14, 22) if act else self.C["text"])
            surf.blit(ft, ft.get_rect(center=fr.center))

        clr_r = pygame.Rect(SCREEN_W - 102, 525, 74, 22)
        self.ui_rects["log_clear"] = clr_r
        pygame.draw.rect(surf, self.C["panel_alt"], clr_r, border_radius=4)
        surf.blit(self.font_xs.render("CLEAR", True, self.C["muted"]), (clr_r.x + 18, clr_r.y + 4))

        if self.secrets.visualizer_mode:
            bars = 48
            bw = (l_panel.w - 64) // bars
            for b in range(bars):
                amp = int(20 + 95 * abs(math.sin(self.uptime * 5.0 + b * 0.35)) * (0.4 + self.avg_cpu_load / 100.0))
                bx = l_panel.x + 32 + b * bw
                by = l_panel.bottom - 20 - amp
                pygame.draw.rect(surf, self.C["accent"], (bx, by, max(3, bw - 3), amp), border_radius=2)
        elif self.secrets.credits_active:
            cy = l_panel.y + 56
            for cline in self.secrets.credits_lines:
                surf.blit(self.font_sm.render(cline, True, (255, 215, 64)), (28, cy))
                cy += 26
        else:
            filtered = [item for item in self.logs if self.log_filter == "ALL" or item[0] == self.log_filter]
            ly = l_panel.y + 56
            for _, msg, col in filtered[-7:]:
                surf.blit(self.font_xs.render(msg, True, col), (28, ly))
                ly += 22

        # Hidden corner pixels (#15 bottom-left Pong, #16 top-right Clippy)
        self.ui_rects["pixel_bottom_left"] = pygame.Rect(0, SCREEN_H - 18, 18, 18)
        self.ui_rects["pixel_top_right"] = pygame.Rect(SCREEN_W - 18, 0, 18, 18)
        pygame.draw.rect(surf, self.C["accent"], (3, SCREEN_H - 6, 3, 3))
        pygame.draw.rect(surf, self.C["warn"], (SCREEN_W - 6, 3, 3, 3))

        # Subtle clickable malware trigger icon in bottom-right corner of log panel
        sec_trig = pygame.Rect(l_panel.right - 34, l_panel.bottom - 28, 22, 20)
        self.ui_rects["secret_antivirus_icon"] = sec_trig
        pygame.draw.rect(surf, (28, 14, 38), sec_trig, border_radius=3)
        pygame.draw.rect(surf, (128, 56, 178), sec_trig, width=1, border_radius=3)
        surf.blit(self.font_xs.render("v", True, (176, 98, 232)), (sec_trig.x + 7, sec_trig.y + 2))

        if self.dragging_proc is not None:
            dr = pygame.Rect(mpos[0] - 90, mpos[1] - 16, 180, 32)
            pygame.draw.rect(surf, self.C["panel_alt"], dr, border_radius=5)
            pygame.draw.rect(surf, self.dragging_proc.color, dr, width=2, border_radius=5)
            surf.blit(self.font_xs.render(f"Drop: {self.dragging_proc.name}", True, self.C["text"]), (dr.x + 10, dr.y + 9))

        for pt in self.particles:
            pygame.draw.circle(surf, pt.color, (int(pt.x), int(pt.y)), int(pt.size))
        for pop in self.popups:
            ps = self.font_sm.render(pop.text, True, pop.color)
            surf.blit(ps, ps.get_rect(center=(int(pop.x), int(pop.y))))

    def _draw_sparkline(
        self,
        surf: pygame.Surface,
        rect: pygame.Rect,
        series: List[float],
        max_val: float,
        label: str,
        col: Tuple[int, int, int],
    ) -> None:
        pygame.draw.rect(surf, self.C["bg"], rect, border_radius=4)
        pygame.draw.rect(surf, self.C["border"], rect, width=1, border_radius=4)
        latest = series[-1] if series else 0.0
        surf.blit(self.font_xs.render(f"{label}: {latest:.1f}", True, col), (rect.x + 8, rect.y + 6))
        if len(series) >= 2:
            pts: List[Tuple[int, int]] = []
            plot_x = rect.x + 8
            plot_w = max(1, rect.w - 16)
            plot_y = rect.y + 28
            plot_h = max(1, rect.h - 36)
            for idx, val in enumerate(series):
                px = plot_x + int((idx / (len(series) - 1)) * plot_w)
                ratio = max(0.0, min(1.0, val / max(1e-5, max_val)))
                py = plot_y + plot_h - int(ratio * plot_h)
                pts.append((px, py))
            pygame.draw.lines(surf, col, False, pts, 2)

    def render_pause_overlay(self, surf: pygame.Surface, mpos: Tuple[int, int]) -> None:
        dim = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        dim.fill((6, 9, 14, 185))
        surf.blit(dim, (0, 0))

        box = pygame.Rect(SCREEN_W // 2 - 270, 120, 540, 520)
        pygame.draw.rect(surf, self.C["panel"], box, border_radius=8)
        pygame.draw.rect(surf, self.C["accent"], box, width=2, border_radius=8)
        surf.blit(self.font_xl.render("SIMULATION PAUSED", True, self.C["accent"]), (box.x + 95, box.y + 22))

        toggles = [
            ("tog_sfx", f"SFX Audio: {'ON' if self.audio.enabled_sfx else 'OFF'}", box.y + 84),
            ("tog_amb", f"Ambient Hum: {'ON' if self.audio.enabled_ambience else 'OFF'}", box.y + 132),
            ("tog_shake", f"Screen Shake: {'ON' if self.meta.get('screen_shake', True) else 'OFF'}", box.y + 180),
            ("tog_fps", f"FPS Counter: {'ON' if self.meta.get('show_fps', True) else 'OFF'}", box.y + 228),
            ("tog_scale", f"Window Scale: {self.windowed_scale:.2f}x (Cycle)", box.y + 276),
        ]
        for key, lbl, ty in toggles:
            r = pygame.Rect(box.x + 65, ty, 410, 38)
            self.ui_rects[key] = r
            pygame.draw.rect(surf, self.C["panel_alt"], r, border_radius=5)
            pygame.draw.rect(surf, self.C["border"], r, width=1, border_radius=5)
            surf.blit(self.font_sm.render(lbl, True, self.C["text"]), (r.x + 16, r.y + 11))

        res_r = pygame.Rect(box.x + 65, box.y + 344, 195, 44)
        upd_r = pygame.Rect(box.x + 280, box.y + 344, 195, 44)
        bench_r = pygame.Rect(box.x + 65, box.y + 398, 195, 42)
        title_r = pygame.Rect(box.x + 280, box.y + 398, 195, 42)
        self.ui_rects["resume"] = res_r
        self.ui_rects["check_updates"] = upd_r
        self.ui_rects["secret_benchmark"] = bench_r
        self.ui_rects["to_title"] = title_r

        pygame.draw.rect(surf, self.C["good"], res_r, border_radius=6)
        rt = self.font_md.render("RESUME", True, (10, 14, 22))
        surf.blit(rt, rt.get_rect(center=res_r.center))

        pygame.draw.rect(surf, self.C["accent_2"], upd_r, border_radius=6)
        ut = self.font_xs.render("CHECK UPDATES", True, self.C["text"])
        surf.blit(ut, ut.get_rect(center=upd_r.center))

        pygame.draw.rect(surf, (42, 34, 18), bench_r, border_radius=6)
        pygame.draw.rect(surf, (255, 215, 64), bench_r, width=1, border_radius=6)
        bt = self.font_xs.render("BENCHMARK (5s)", True, (255, 215, 64))
        surf.blit(bt, bt.get_rect(center=bench_r.center))

        pygame.draw.rect(surf, self.C["panel_alt"], title_r, border_radius=6)
        pygame.draw.rect(surf, self.C["border"], title_r, width=1, border_radius=6)
        tt = self.font_xs.render("TITLE SCREEN", True, self.C["warn"])
        surf.blit(tt, tt.get_rect(center=title_r.center))

    def render_secrets_overlay(self, surf: pygame.Surface, mpos: Tuple[int, int]) -> None:
        """Render active secret modes, mini-games, pop-in assistants, and hidden panels."""
        sec = self.secrets
        # #6: Matrix rain
        if sec.matrix_timer > 0.0:
            glyphs = "01アイウエオカキクケコSILICON"
            for idx, dy in enumerate(sec.matrix_drops):
                gx = idx * 20 + 6
                ch = glyphs[(idx + int(self.uptime * 12)) % len(glyphs)]
                surf.blit(self.font_xs.render(ch, True, (64, 255, 118)), (gx, int(dy)))

        # #33: ASCII cat.exe
        if sec.cat_active and self.screen_state == "PLAYING":
            cat_r = pygame.Rect(int(sec.cat_x), 74, 62, 24)
            self.ui_rects["secret_cat"] = cat_r
            surf.blit(self.font_xs.render("=^._.^=", True, (255, 210, 140)), (cat_r.x, cat_r.y + 4))

        # #34: Rogue goose.exe
        if sec.goose_active and self.screen_state == "PLAYING":
            goose_r = pygame.Rect(int(sec.goose_x), int(sec.goose_y), 74, 28)
            self.ui_rects["secret_goose"] = goose_r
            pygame.draw.rect(surf, (245, 245, 245), goose_r, border_radius=6)
            surf.blit(self.font_xs.render("GOOSE! >o", True, (20, 20, 25)), (goose_r.x + 6, goose_r.y + 7))

        # #16: Clippy Assistant
        if sec.clippy_active:
            clip_r = pygame.Rect(int(sec.clippy_x), int(sec.clippy_y), 255, 74)
            self.ui_rects["secret_clippy"] = clip_r
            pygame.draw.rect(surf, (255, 250, 205), clip_r, border_radius=8)
            pygame.draw.rect(surf, (60, 60, 60), clip_r, width=2, border_radius=8)
            surf.blit(self.font_xs.render("It looks like you're crashing!", True, (20, 20, 20)), (clip_r.x + 12, clip_r.y + 14))
            surf.blit(self.font_xs.render("[Click me to swat +50 CYC]", True, (90, 90, 90)), (clip_r.x + 12, clip_r.y + 42))

        # #39: Bouncing DVD Logo
        if sec.dvd_active:
            dc = pygame.Color(0)
            dc.hsva = (sec.dvd_hue, 90, 100, 100)
            dvd_r = pygame.Rect(int(sec.dvd_x), int(sec.dvd_y), 92, 42)
            pygame.draw.rect(surf, (dc.r, dc.g, dc.b), dvd_r, border_radius=8)
            dt = self.font_md.render("DVD", True, (12, 14, 20))
            surf.blit(dt, dt.get_rect(center=dvd_r.center))

        # #40: IT'S OVER 9000! banner
        if sec.over9000_timer > 0.0:
            bt = self.font_xl.render("IT'S OVER 9000!!!", True, (255, 215, 64))
            surf.blit(bt, bt.get_rect(center=(SCREEN_W // 2, 155)))

        # #28: Memory Snake mini-game overlay
        if sec.snake_active:
            sbox = pygame.Rect(SCREEN_W // 2 - 200, 175, 400, 250)
            pygame.draw.rect(surf, (12, 18, 28), sbox, border_radius=8)
            pygame.draw.rect(surf, self.C["good"], sbox, width=2, border_radius=8)
            surf.blit(self.font_sm.render(f"MEMORY SNAKE // DEFRAGGED: {sec.snake_eaten}", True, self.C["good"]), (sbox.x + 16, sbox.y + 10))
            gx0, gy0 = sbox.x + 40, sbox.y + 42
            for sx, sy in sec.snake_body:
                pygame.draw.rect(surf, self.C["accent"], (gx0 + sx * 20, gy0 + sy * 20, 18, 18), border_radius=3)
            fx, fy = sec.snake_food
            pygame.draw.rect(surf, self.C["warn"], (gx0 + fx * 20, gy0 + fy * 20, 18, 18), border_radius=4)

        # #11: BIOS Backdoor Panel
        if sec.bios_open:
            bbox = pygame.Rect(SCREEN_W // 2 - 240, 180, 480, 260)
            pygame.draw.rect(surf, (12, 22, 68), bbox, border_radius=6)
            pygame.draw.rect(surf, (140, 190, 255), bbox, width=2, border_radius=6)
            surf.blit(self.font_lg.render("HIDDEN BIOS BACKDOOR", True, (255, 255, 255)), (bbox.x + 20, bbox.y + 18))
            v_r = pygame.Rect(bbox.x + 20, bbox.y + 70, 440, 38)
            f_r = pygame.Rect(bbox.x + 20, bbox.y + 122, 440, 38)
            c_r = pygame.Rect(bbox.x + 20, bbox.y + 184, 440, 40)
            self.ui_rects["bios_volt"] = v_r
            self.ui_rects["bios_fan"] = f_r
            self.ui_rects["bios_close"] = c_r
            pygame.draw.rect(surf, (24, 42, 110), v_r, border_radius=4)
            pygame.draw.rect(surf, (24, 42, 110), f_r, border_radius=4)
            pygame.draw.rect(surf, (200, 220, 255), c_r, border_radius=4)
            surf.blit(self.font_sm.render(f"Core Vcore Voltage: {sec.bios_voltage:.2f}V [Click to Cycle]", True, (255, 255, 255)), (v_r.x + 14, v_r.y + 10))
            surf.blit(self.font_sm.render(f"Fan Curve Aggression: {sec.bios_fan_curve:.2f}x [Click to Cycle]", True, (255, 255, 255)), (f_r.x + 14, f_r.y + 10))
            surf.blit(self.font_sm.render("SAVE & EXIT BIOS", True, (12, 22, 68)), (c_r.x + 150, c_r.y + 11))

        # #14: Changelog & Developer Console
        if sec.dev_console_open:
            dbox = pygame.Rect(SCREEN_W // 2 - 280, 165, 560, 300)
            pygame.draw.rect(surf, (14, 16, 24), dbox, border_radius=6)
            pygame.draw.rect(surf, (255, 215, 64), dbox, width=2, border_radius=6)
            surf.blit(self.font_lg.render(f"CHANGELOG & DEV CONSOLE (v{APP_VERSION})", True, (255, 215, 64)), (dbox.x + 20, dbox.y + 16))
            notes = [
                f"- Secrets Discovered: {len(sec.unlocked)} / 50",
                "- Added Antivirus Interceptor & 50 Hidden Easter Eggs",
                "- Tip: Try Konami code, sudo, matrix, overvolt, dvd, nyan",
                "- Tip: Triple-click logo, 10x click temp, double-click DEFRAG",
            ]
            ny = dbox.y + 62
            for ln in notes:
                surf.blit(self.font_xs.render(ln, True, self.C["text"]), (dbox.x + 20, ny))
                ny += 28
            dc_r = pygame.Rect(dbox.x + 20, dbox.bottom - 54, 520, 36)
            self.ui_rects["dev_close"] = dc_r
            pygame.draw.rect(surf, self.C["accent"], dc_r, border_radius=5)
            surf.blit(self.font_sm.render("CLOSE CONSOLE", True, (10, 14, 22)), (dc_r.x + 200, dc_r.y + 10))

        # #18: Emergency Task Manager (time frozen)
        if sec.taskmgr_open:
            tbox = pygame.Rect(SCREEN_W // 2 - 260, 150, 520, 340)
            pygame.draw.rect(surf, (22, 26, 36), tbox, border_radius=6)
            pygame.draw.rect(surf, self.C["good"], tbox, width=2, border_radius=6)
            surf.blit(self.font_lg.render("EMERGENCY TASK MANAGER [TIME FROZEN]", True, self.C["good"]), (tbox.x + 18, tbox.y + 16))
            purge_r = pygame.Rect(tbox.x + 18, tbox.y + 64, 484, 42)
            close_tm = pygame.Rect(tbox.x + 18, tbox.bottom - 54, 484, 38)
            self.ui_rects["tm_purge_malware"] = purge_r
            self.ui_rects["tm_close"] = close_tm
            pygame.draw.rect(surf, self.C["bad"], purge_r, border_radius=5)
            surf.blit(self.font_sm.render("END ALL MALWARE & HIGH-HEAT PROCESSES", True, (255, 255, 255)), (purge_r.x + 70, purge_r.y + 12))
            pygame.draw.rect(surf, self.C["panel_alt"], close_tm, border_radius=5)
            surf.blit(self.font_sm.render("RESUME KERNEL CLOCK", True, self.C["text"]), (close_tm.x + 160, close_tm.y + 10))

        # #41: PSU Wire-Cut Mini-Event
        if sec.wirecut_open:
            wbox = pygame.Rect(SCREEN_W // 2 - 230, 210, 460, 210)
            pygame.draw.rect(surf, (32, 14, 18), wbox, border_radius=8)
            pygame.draw.rect(surf, self.C["bad"], wbox, width=2, border_radius=8)
            surf.blit(self.font_lg.render("PSU OVERLOAD! CUT A WIRE!", True, self.C["warn"]), (wbox.x + 70, wbox.y + 20))
            red_r = pygame.Rect(wbox.x + 30, wbox.y + 85, 180, 54)
            blu_r = pygame.Rect(wbox.x + 250, wbox.y + 85, 180, 54)
            self.ui_rects["cut_red"] = red_r
            self.ui_rects["cut_blue"] = blu_r
            pygame.draw.rect(surf, (210, 44, 44), red_r, border_radius=6)
            pygame.draw.rect(surf, (44, 110, 220), blu_r, border_radius=6)
            surf.blit(self.font_md.render("SNIP RED", True, (255, 255, 255)), (red_r.x + 48, red_r.y + 18))
            surf.blit(self.font_md.render("SNIP BLUE", True, (255, 255, 255)), (blu_r.x + 44, blu_r.y + 18))

        # #4: Prank BSOD wink screen
        if sec.prank_bsod_timer > 0.0:
            surf.fill((14, 58, 138))
            surf.blit(self.font_xl.render(";)  JUST KIDDING! +150 CYC", True, (255, 255, 255)), (120, 180))
            surf.blit(self.font_lg.render("Rebooting back into your active session...", True, (220, 235, 255)), (120, 240))

    def render_bsod(self, surf: pygame.Surface) -> None:
        surf.fill((14, 58, 138))
        face = ":)  KERNEL PANIC // SECOND CHANCE READY" if self.secrets.bsod_happy else ":(  KERNEL PANIC // SYSTEM HALTED"
        face_r = pygame.Rect(68, 68, 520, 44)
        self.ui_rects["bsod_face"] = face_r
        surf.blit(self.font_xl.render(face, True, (255, 255, 255)), (72, 74))
        surf.blit(self.font_lg.render(f"STOP CODE: {self.bsod_code}", True, (255, 232, 130)), (72, 132))
        surf.blit(self.font_md.render(f"Culprit Module: {self.bsod_culprit}", True, (230, 240, 255)), (72, 174))
        surf.blit(
            self.font_md.render(
                f"Uptime: {self.uptime:.1f}s  |  Completed Tasks: {self.completed_count}  |  Peak Temp: {self.max_core_temp:.1f}°C",
                True,
                (230, 240, 255),
            ),
            (72, 208),
        )

        reb_r = pygame.Rect(72, 275, 260, 52)
        tit_r = pygame.Rect(352, 275, 240, 52)
        self.ui_rects["bsod_reboot"] = reb_r
        self.ui_rects["bsod_title"] = tit_r

        pygame.draw.rect(surf, (255, 255, 255), reb_r, border_radius=6)
        rt = self.font_md.render("REBOOT NOW [R]", True, (14, 58, 138))
        surf.blit(rt, rt.get_rect(center=reb_r.center))

        pygame.draw.rect(surf, (24, 82, 182), tit_r, border_radius=6)
        pygame.draw.rect(surf, (255, 255, 255), tit_r, width=1, border_radius=6)
        tt = self.font_md.render("TITLE SCREEN", True, (255, 255, 255))
        surf.blit(tt, tt.get_rect(center=tit_r.center))

    def render_tooltip(self, surf: pygame.Surface, mpos: Tuple[int, int]) -> None:
        w = max(self.font_xs.size(line)[0] for line in self.tooltip_lines) + 20
        h = len(self.tooltip_lines) * 18 + 12
        x = min(SCREEN_W - w - 10, mpos[0] + 14)
        y = min(SCREEN_H - h - 10, mpos[1] + 14)
        box = pygame.Rect(x, y, w, h)
        pygame.draw.rect(surf, (10, 14, 22), box, border_radius=5)
        pygame.draw.rect(surf, self.C["accent"], box, width=1, border_radius=5)
        ty = y + 6
        for line in self.tooltip_lines:
            surf.blit(self.font_xs.render(line, True, self.C["text"]), (x + 10, ty))
            ty += 18

    # ==========================================================================
    # INPUT HANDLING
    # ==========================================================================
    def handle_events(self) -> bool:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False

            if event.type == pygame.VIDEORESIZE and not self.fullscreen:
                self.screen = pygame.display.set_mode((max(960, event.w), max(600, event.h)), pygame.RESIZABLE)

            elif event.type == pygame.KEYDOWN:
                if self.secrets.on_key_down(event):
                    continue

                if self.secrets.snake_active:
                    if event.key in (pygame.K_UP, pygame.K_w) and self.secrets.snake_dir != (0, 1):
                        self.secrets.snake_dir = (0, -1)
                    elif event.key in (pygame.K_DOWN, pygame.K_s) and self.secrets.snake_dir != (0, -1):
                        self.secrets.snake_dir = (0, 1)
                    elif event.key in (pygame.K_LEFT, pygame.K_a) and self.secrets.snake_dir != (1, 0):
                        self.secrets.snake_dir = (-1, 0)
                    elif event.key in (pygame.K_RIGHT, pygame.K_d) and self.secrets.snake_dir != (-1, 0):
                        self.secrets.snake_dir = (1, 0)
                    elif event.key == pygame.K_ESCAPE:
                        self.secrets.snake_active = False
                    continue

                if self.secrets.pong_active and event.key in (pygame.K_UP, pygame.K_DOWN, pygame.K_w, pygame.K_s):
                    step = -0.14 if event.key in (pygame.K_UP, pygame.K_w) else 0.14
                    self.secrets.pong_pad_y = max(0.15, min(0.85, self.secrets.pong_pad_y + step))
                    continue

                if event.key == pygame.K_F11:
                    self.fullscreen = not self.fullscreen
                    self.apply_display_settings()
                    continue

                if self.updater.snapshot()["overlay_open"]:
                    if event.key == pygame.K_ESCAPE:
                        with self.updater.lock:
                            self.updater.overlay_open = False
                    continue

                if self.screen_state == "BOOT":
                    self.screen_state = "TITLE"
                    continue

                if self.screen_state in ("BSOD", "ANTIVIRUS"):
                    if event.key in (pygame.K_r, pygame.K_RETURN, pygame.K_SPACE) and self.screen_state == "BSOD":
                        self.init_run_state()
                        self.screen_state = "PLAYING"
                    elif event.key == pygame.K_ESCAPE:
                        if self.screen_state == "ANTIVIRUS":
                            self.exit_antivirus_early()
                        else:
                            self.screen_state = "TITLE"
                    continue

                if event.key in (pygame.K_ESCAPE, pygame.K_p) and self.screen_state in ("PLAYING", "PAUSED"):
                    self.screen_state = "PAUSED" if self.screen_state == "PLAYING" else "PLAYING"
                    continue

                if self.screen_state == "PLAYING":
                    if event.key == pygame.K_v:
                        self.launch_antivirus_minigame()
                    elif event.key in (pygame.K_TAB, pygame.K_DOWN):
                        if self.ready_queue:
                            cur = self._find_selected_or_first_proc()
                            idx = self.ready_queue.index(cur) if cur in self.ready_queue else -1
                            self.selected_pid = self.ready_queue[(idx + 1) % len(self.ready_queue)].pid
                    elif event.key == pygame.K_UP:
                        if self.ready_queue:
                            cur = self._find_selected_or_first_proc()
                            idx = self.ready_queue.index(cur) if cur in self.ready_queue else 0
                            self.selected_pid = self.ready_queue[(idx - 1) % len(self.ready_queue)].pid
                    elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                        c_idx = event.key - pygame.K_1
                        proc = self._find_selected_or_first_proc()
                        if proc is not None:
                            self.assign_proc_to_core(proc, c_idx)
                    elif event.key == pygame.K_k:
                        self.kill_selected_or_queued_proc()
                    elif event.key == pygame.K_SPACE:
                        self.trigger_fan_boost()
                    elif event.key == pygame.K_d:
                        self.trigger_defrag()

            elif event.type == pygame.MOUSEBUTTONDOWN:
                pos = self.window_to_canvas(event.pos)
                if event.button == 1:
                    self._handle_left_click(pos)
                elif event.button == 3 and self.screen_state == "PLAYING":
                    self._handle_right_click(pos)

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                pos = self.window_to_canvas(event.pos)
                if self.dragging_proc is not None:
                    dropped_proc = self.dragging_proc
                    self.dragging_proc = None
                    # #19: Dragging process outside window edge yeets it into the void
                    if pos[0] <= 12 or pos[0] >= SCREEN_W - 12 or pos[1] <= 12 or pos[1] >= SCREEN_H - 12:
                        if not self.secrets.void_yeet_used and dropped_proc in self.ready_queue:
                            self.secrets.void_yeet_used = True
                            self.ready_queue.remove(dropped_proc)
                            if self.selected_pid == dropped_proc.pid:
                                self.selected_pid = self.ready_queue[0].pid if self.ready_queue else None
                            self.audio.play("yeet")
                            self.secrets.unlock(19, f"YEETED {dropped_proc.name} INTO THE VOID!")
                        continue
                    for i in range(len(self.cores)):
                        cr = self.ui_rects.get(f"core_{i}")
                        if cr and cr.collidepoint(pos):
                            self.assign_proc_to_core(dropped_proc, i)
                            break

        return True

    def _handle_right_click(self, pos: Tuple[int, int]) -> None:
        now_t = time.monotonic()
        for i in range(len(self.cores)):
            cr = self.ui_rects.get(f"core_{i}")
            if cr and cr.collidepoint(pos):
                # #37: Triple-right-click a core -> Australia Mode
                clicks = [t for t in self.secrets.core_rclicks[i] if now_t - t <= 1.2] + [now_t]
                self.secrets.core_rclicks[i] = clicks
                if len(clicks) >= 3:
                    self.secrets.core_rclicks[i].clear()
                    if i in self.secrets.australia_cores:
                        self.secrets.australia_cores.remove(i)
                    else:
                        self.secrets.australia_cores.add(i)
                    self.secrets.unlock(37, f"AUSTRALIA MODE ON CORE #{i + 1}!")
                self.preempt_core_task(i, 0)
                return

        # #17: Right-click empty space 5 times -> golden bitcoin_miner.exe
        self.secrets.empty_rclicks += 1
        if self.secrets.empty_rclicks >= 5:
            self.secrets.empty_rclicks = 0
            if len(self.ready_queue) < 10:
                self.ready_queue.insert(
                    0,
                    ProcessTask(
                        pid=self.next_pid,
                        name="bitcoin_miner.exe",
                        kind="BG",
                        cycles_left=45.0,
                        cycles_total=45.0,
                        ram_mb=320.0,
                        heat_rate=3.0,
                        watts=22.0,
                        priority=3,
                        deadline=45.0,
                        color=(255, 215, 64),
                    ),
                )
                self.next_pid += 1
            self.secrets.unlock(17, "GOLDEN BITCOIN_MINER.EXE SPAWNED!")

    def _handle_left_click(self, pos: Tuple[int, int]) -> None:
        if self.screen_state == "BOOT":
            self.screen_state = "TITLE"
            return

        if self.updater.snapshot()["overlay_open"]:
            if "upd_close" in self.ui_rects and self.ui_rects["upd_close"].collidepoint(pos):
                with self.updater.lock:
                    self.updater.overlay_open = False
                return
            if "upd_save_opt" in self.ui_rects and self.ui_rects["upd_save_opt"].collidepoint(pos):
                snap = self.updater.snapshot()
                new_save = not bool(snap["save_auto_update_choice"])
                self.updater.configure_auto_update(bool(snap["auto_update_enabled"]), new_save)
                self.meta["save_auto_update_option"] = new_save
                if not new_save:
                    self.meta["auto_update"] = False
                self._save_meta()
                self.audio.play("click")
                return
            if "upd_auto_yes" in self.ui_rects and self.ui_rects["upd_auto_yes"].collidepoint(pos):
                snap = self.updater.snapshot()
                save_opt = bool(snap["save_auto_update_choice"])
                self.updater.configure_auto_update(True, save_opt)
                if save_opt:
                    self.meta["auto_update"] = True
                    self.meta["save_auto_update_option"] = True
                    self._save_meta()
                self.updater.install_async()
                return
            if "upd_install" in self.ui_rects and self.ui_rects["upd_install"].collidepoint(pos):
                self.updater.install_async()
                return
            if "upd_restart" in self.ui_rects and self.ui_rects["upd_restart"].collidepoint(pos):
                self.updater.restart_application()
                return
            if "upd_recheck" in self.ui_rects and self.ui_rects["upd_recheck"].collidepoint(pos):
                self.updater.check_async(show_overlay=True)
                return
            return

        if self.screen_state == "ANTIVIRUS":
            if "av_return" in self.ui_rects and self.ui_rects["av_return"].collidepoint(pos):
                self.exit_antivirus_early()
                return
            if self.av_victory_timer > 0.0:
                self.complete_antivirus_purge()
                return
            self._fire_av_laser(pos)
            return

        if self.screen_state == "BSOD":
            if "bsod_face" in self.ui_rects and self.ui_rects["bsod_face"].collidepoint(pos):
                if not self.secrets.bsod_second_chance_used:
                    self.secrets.bsod_second_chance_used = True
                    self.secrets.bsod_happy = True
                    self.stability = 35.0
                    for c in self.cores:
                        c.temp = 55.0
                    self.screen_state = "PLAYING"
                    self.secrets.unlock(45, "HAPPY BSOD :) SECOND CHANCE GRANTED!")
                return
            if "bsod_reboot" in self.ui_rects and self.ui_rects["bsod_reboot"].collidepoint(pos):
                self.init_run_state()
                self.screen_state = "PLAYING"
            elif "bsod_title" in self.ui_rects and self.ui_rects["bsod_title"].collidepoint(pos):
                self.screen_state = "TITLE"
            return

        for key, rect in self.ui_rects.items():
            if not rect.collidepoint(pos):
                continue

            if key == "cpu_logo":
                now_t = time.monotonic()
                self.secrets.logo_clicks = [t for t in self.secrets.logo_clicks if now_t - t <= 1.2] + [now_t]
                if len(self.secrets.logo_clicks) >= 3:
                    self.secrets.logo_clicks.clear()
                    self.secrets.bios_open = True
                    self.secrets.unlock(11, "BIOS BACKDOOR PANEL UNLOCKED!")
                return
            if key == "bios_volt":
                volts = [1.10, 1.25, 1.40, 1.55]
                self.secrets.bios_voltage = volts[(volts.index(self.secrets.bios_voltage) + 1) % len(volts)]
                return
            if key == "bios_fan":
                curves = [0.8, 1.0, 1.35, 1.75]
                self.secrets.bios_fan_curve = curves[(curves.index(self.secrets.bios_fan_curve) + 1) % len(curves)]
                return
            if key == "bios_close":
                self.secrets.bios_open = False
                return
            if key == "version_label":
                self.secrets.dev_console_open = True
                self.secrets.unlock(14, "DEV CHANGELOG CONSOLE OPENED!")
                return
            if key == "dev_close":
                self.secrets.dev_console_open = False
                return
            if key == "temp_readout":
                self.secrets.temp_clicks += 1
                if self.secrets.temp_clicks == 10:
                    self.secrets.unlock(12, "LN2 EMERGENCY DUMP BUTTON REVEALED!")
                return
            if key == "ln2_dump":
                for c in self.cores:
                    c.temp = 12.0
                self.secrets.temp_clicks = 0
                self.spawn_popup(740, 120, "LN2 DUMP! CORES COOLED!", (150, 235, 255))
                return
            if key == "ram_bar":
                ram_pct = ((self.used_ram_gb + self.fragmented_ram_gb) / max(1.0, self.total_ram_gb)) * 100.0
                if ram_pct >= 95.0:
                    self.total_ram_gb += 4.0
                    self.secrets.unlock(13, "DOWNLOADED +4 GB MORE RAM!")
                return
            if key == "pixel_bottom_left":
                self.secrets.pong_active = not self.secrets.pong_active
                self.secrets.unlock(15, "TELEMETRY MINI-PONG LAUNCHED!")
                return
            if key == "pixel_top_right":
                self.secrets.clippy_active = True
                self.secrets.unlock(16, "CLIPPY ASSISTANT SPAWNED!")
                return
            if key == "secret_clippy":
                self.secrets.clippy_active = False
                self.cycles += 50
                self.spawn_popup(pos[0], pos[1], "SWATTED CLIPPY +50 CYC!", self.C["good"])
                return
            if key == "secret_cat":
                self.secrets.cat_active = False
                self.stability = min(100.0, self.stability + 10.0)
                self.audio.play("meow")
                self.secrets.unlock(33, "PETTED CAT.EXE! +10% STABILITY!")
                return
            if key == "secret_goose":
                self.secrets.goose_active = False
                self.cycles += 65
                self.secrets.unlock(34, "CAUGHT ROGUE GOOSE.EXE! +65 CYC!")
                return
            if key == "log_ping":
                self.cycles += 25
                self.secrets.unlock(36, "PONG! 4ms LATENCY (+25 CYC)!")
                return
            if key == "sparking_wire":
                self.secrets.wirecut_open = True
                self.secrets.wirecut_safe_wire = random.choice(["RED", "BLUE"])
                return
            if key in ("cut_red", "cut_blue"):
                picked = "RED" if key == "cut_red" else "BLUE"
                self.secrets.wirecut_open = False
                if picked == self.secrets.wirecut_safe_wire:
                    self.psu_limit_watts += 100.0
                    self.secrets.unlock(41, "DEFUSED PSU WIRE! +100W LIMIT!")
                else:
                    self.stability = max(5.0, self.stability - 20.0)
                    self.log("ERR", "Wrong wire snipped! -20% stability!", self.C["bad"])
                return
            if key == "tm_purge_malware":
                for c in self.cores:
                    c.tasks = [t for t in c.tasks if t.kind != "MALWARE"]
                self.ready_queue = [p for p in self.ready_queue if p.kind != "MALWARE"]
                self.secrets.taskmgr_open = False
                return
            if key == "tm_close":
                self.secrets.taskmgr_open = False
                return
            if key == "turbo_btn":
                self.secrets.turbo_locked = not self.secrets.turbo_locked
                self.audio.play("fan")
                self.secrets.unlock(32, "100% JET-ENGINE TURBO FAN LOCKED!")
                return
            if key == "secret_benchmark":
                self.screen_state = "PLAYING"
                self.secrets.benchmark_timer = 5.0
                self.secrets.unlock(46, "SYNTHETIC STRESS BENCHMARK STARTED (5s)!")
                return
            if key == "phantom_gap":
                if self.ram_lvl >= 1 and len(self.cores) == 4:
                    self.cores.append(CpuCore(core_id=4, temp=38.0))
                    self.secrets.phantom_core_timer = 20.0
                    self.secrets.unlock(48, "PHANTOM CORE #5 ACTIVATED FOR 20s!")
                return

            if key.startswith("diff_"):
                dkey = key.replace("diff_", "", 1)
                self.meta["difficulty"] = dkey
                self._save_meta()
                self.audio.play("click")
                return
            if key.startswith("theme_"):
                tkey = key.replace("theme_", "", 1)
                self.set_theme(tkey)
                self.audio.play("click")
                return
            if key == "start_game":
                self.init_run_state()
                self.screen_state = "PLAYING"
                self.audio.play("upgrade")
                return
            if key == "check_updates":
                self.updater.check_async(show_overlay=True)
                return
            if key == "pause_btn":
                self.screen_state = "PAUSED"
                return
            if key in ("secret_antivirus", "secret_antivirus_icon"):
                self.launch_antivirus_minigame()
                return
            if key == "resume":
                self.screen_state = "PLAYING"
                return
            if key == "to_title":
                self.screen_state = "TITLE"
                return
            if key == "tog_sfx":
                self.audio.enabled_sfx = not self.audio.enabled_sfx
                self.meta["sfx"] = self.audio.enabled_sfx
                self._save_meta()
                return
            if key == "tog_amb":
                self.audio.enabled_ambience = not self.audio.enabled_ambience
                self.meta["ambience"] = self.audio.enabled_ambience
                self._save_meta()
                return
            if key == "tog_shake":
                self.meta["screen_shake"] = not bool(self.meta.get("screen_shake", True))
                self._save_meta()
                return
            if key == "tog_fps":
                self.meta["show_fps"] = not bool(self.meta.get("show_fps", True))
                self._save_meta()
                return
            if key == "tog_scale":
                scales = [1.0, 1.15, 1.25, 0.85]
                cur_i = scales.index(self.windowed_scale) if self.windowed_scale in scales else 0
                self.windowed_scale = scales[(cur_i + 1) % len(scales)]
                self.fullscreen = False
                self.apply_display_settings()
                return
            if key == "fan_boost":
                self.trigger_fan_boost()
                return
            if key == "defrag_btn":
                now_t = time.monotonic()
                if now_t - self.secrets.defrag_last_click <= 0.45:
                    self.secrets.snake_active = True
                    self.secrets.snake_body = [(5, 4), (4, 4), (3, 4)]
                    self.secrets.snake_dir = (1, 0)
                    self.secrets.snake_eaten = 0
                    self.secrets.unlock(28, "DEFRAG MEMORY SNAKE MINI-GAME LAUNCHED!")
                self.secrets.defrag_last_click = now_t
                self.trigger_defrag()
                return
            if key == "kill_btn":
                self.kill_selected_or_queued_proc()
                return
            if key == "up_overclock":
                self.buy_upgrade("overclock")
                return
            if key == "up_cooling":
                self.buy_upgrade("cooling")
                return
            if key == "up_ram":
                self.buy_upgrade("ram")
                return
            if key == "up_psu":
                self.buy_upgrade("psu")
                return
            if key.startswith("logflt_"):
                self.log_filter = key.replace("logflt_", "", 1)
                return
            if key == "log_clear":
                self.logs.clear()
                return
            if key.startswith("qproc_"):
                pid = int(key.replace("qproc_", "", 1))
                for proc in self.ready_queue:
                    if proc.pid == pid:
                        self.selected_pid = pid
                        self.dragging_proc = proc
                        self.audio.play("click")
                        return
            if key.startswith("core_"):
                c_idx = int(key.replace("core_", "", 1))
                proc = self._find_selected_or_first_proc()
                if proc is not None:
                    self.assign_proc_to_core(proc, c_idx)
                return

    def run(self) -> None:
        running = True
        while running:
            dt = min(0.05, self.clock.tick(60) / 1000.0)
            running = self.handle_events()
            self.update(dt)
            self.render()
        self.audio.sync_ambience(False)
        pygame.quit()


def main() -> None:
    app = SiliconOverloadApp()
    app.run()


if __name__ == "__main__":
    main()
