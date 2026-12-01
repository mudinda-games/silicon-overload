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
from typing import Dict, List, Optional, Tuple

import pygame

# ==============================================================================
# CONFIGURATION & CONSTANTS
# ==============================================================================
APP_TITLE = "SILICON OVERLOAD // CPU SIM"
APP_VERSION = "3.1.6"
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
}

DIFFICULTY_PRESETS: Dict[str, Dict[str, object]] = {
    "ECO": {
        "label": "Eco Mode",
        "spawn_interval": 2.4,
        "heat_scale": 0.72,
        "psu_watts": 650.0,
        "score_mult": 0.85,
    },
    "WORKSTATION": {
        "label": "Standard Workstation",
        "spawn_interval": 1.65,
        "heat_scale": 1.0,
        "psu_watts": 550.0,
        "score_mult": 1.0,
    },
    "OVERCLOCKED": {
        "label": "Overclocked Rage",
        "spawn_interval": 1.15,
        "heat_scale": 1.32,
        "psu_watts": 500.0,
        "score_mult": 1.35,
    },
    "ZERO_DAY": {
        "label": "Zero-Day Chaos",
        "spawn_interval": 0.85,
        "heat_scale": 1.55,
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
        self.is_git_repo = os.path.isdir(os.path.join(os.path.dirname(script_path), ".git"))
        self.is_frozen = bool(getattr(sys, "frozen", False))
        self._on_degrade_warning: Optional[callable] = None

    def set_degrade_callback(self, cb: Optional[callable]) -> None:
        self._on_degrade_warning = cb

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
                    self.message = f"New version v{remote_ver} available (current v{self.current_version})."
                    self.progress = 1.0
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

            # Ensure the installed script's APP_VERSION matches the verified manifest version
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
                    if replaced:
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

        self.updater = AutoUpdater(
            script_path=os.path.abspath(__file__) if "__file__" in globals() else os.path.join(BASE_DIR, "silicon_overload.py"),
            current_version=APP_VERSION,
            manifest_url=REMOTE_MANIFEST_URL,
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
        if proc not in self.ready_queue:
            return False
        core = self.cores[core_idx]
        if len(core.tasks) >= 2:
            self.log("WARN", f"Core #{core_idx + 1} queue full (max 2 concurrent threads).", self.C["warn"])
            return False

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
        for pop in list(self.popups):
            pop.y -= 28.0 * dt
            pop.life -= dt
            if pop.life <= 0:
                self.popups.remove(pop)
        for pt in list(self.particles):
            pt.x += pt.vx * dt
            pt.y += pt.vy * dt
            pt.life -= dt
            if pt.life <= 0:
                self.particles.remove(pt)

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
        cool_rate = 3.2 + 1.35 * self.cooling_lvl + (8.5 if self.fan_boost_timer > 0.0 else 0.0)

        for idx, core in enumerate(self.cores):
            core.context_switch_cd = max(0.0, core.context_switch_cd - dt)
            throttle = self._throttle_factor(core.temp)

            if core.context_switch_cd > 0.0 or not core.tasks:
                core.load_pct = max(0.0, core.load_pct - 45.0 * dt)
                core.watts = 5.5 + (core.temp - self.ambient_temp) * 0.12
            else:
                share = 1.0 / len(core.tasks)
                core.load_pct = min(100.0, len(core.tasks) * 52.0 * throttle)
                core.watts = 8.0 + sum(t.watts * share for t in core.tasks) * (1.0 + 0.12 * self.overclock_lvl)

                for tk in list(core.tasks):
                    work_done = 14.5 * clock_mult * throttle * share * dt
                    tk.cycles_left -= work_done
                    core.temp += tk.heat_rate * share * dt

                    if tk.kind == "MALWARE":
                        self.stability = max(0.0, self.stability - 1.15 * share * dt)

                    if tk.cycles_left <= 0.0:
                        core.tasks.remove(tk)
                        self.used_ram_gb = max(1.0, self.used_ram_gb - tk.ram_mb / 1024.0)
                        self.completed_count += 1
                        earned = int((22 + tk.priority * 8) * self.score_mult)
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
        surf.blit(self.font_xl.render(APP_TITLE, True, self.C["accent"]), (64, 48))
        surf.blit(
            self.font_md.render(f"Version {APP_VERSION} // Multi-Core Scheduler, Thermal Curves & Auto-Updater", True, self.C["muted"]),
            (64, 88),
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
        surf.blit(self.font_md.render(f"PSU: {self.total_watts:.0f}/{self.psu_limit_watts:.0f}W", True, psu_col), (320, 24))
        ram_used = self.used_ram_gb + self.fragmented_ram_gb
        surf.blit(self.font_md.render(f"RAM: {ram_used:.1f}/{self.total_ram_gb:.0f}GB", True, self.C["accent_2"]), (515, 24))

        if self.boss_name:
            surf.blit(self.font_sm.render(f"BOSS: {self.boss_name} ({self.boss_timer:.1f}s)", True, self.C["warn"]), (710, 25))

        if self.meta.get("show_fps", True):
            fps_s = self.font_xs.render(f"FPS:{int(self.clock.get_fps())}", True, self.C["muted"])
            surf.blit(fps_s, (SCREEN_W - 245, 25))

        # Discreet secret ANTIVIRUS button tucked subtly into the top bar
        av_btn = pygame.Rect(SCREEN_W - 204, 17, 80, 28)
        self.ui_rects["secret_antivirus"] = av_btn
        pygame.draw.rect(surf, (24, 14, 34), av_btn, border_radius=4)
        pygame.draw.rect(surf, (92, 42, 128), av_btn, width=1, border_radius=4)
        av_t = self.font_xs.render("ANTIVIRUS", True, (148, 86, 196))
        surf.blit(av_t, av_t.get_rect(center=av_btn.center))

        pause_btn = pygame.Rect(SCREEN_W - 115, 15, 90, 32)
        self.ui_rects["pause_btn"] = pause_btn
        pygame.draw.rect(surf, self.C["panel_alt"], pause_btn, border_radius=5)
        pygame.draw.rect(surf, self.C["border"], pause_btn, width=1, border_radius=5)
        pt = self.font_sm.render("PAUSE [P]", True, self.C["text"])
        surf.blit(pt, pt.get_rect(center=pause_btn.center))

        # 4 CPU Cores
        for i, core in enumerate(self.cores):
            cr = pygame.Rect(14 + i * 202, 68, 192, 232)
            self.ui_rects[f"core_{i}"] = cr
            t_col = self.C["bad"] if core.temp >= self.throttle_start_temp else (self.C["warn"] if core.temp >= 68 else self.C["good"])
            pygame.draw.rect(surf, self.C["panel"], cr, border_radius=6)
            pygame.draw.rect(surf, t_col if core.temp >= self.throttle_start_temp else self.C["border"], cr, width=2 if core.temp >= self.throttle_start_temp else 1, border_radius=6)

            surf.blit(self.font_md.render(f"CORE #{i + 1}", True, self.C["accent"]), (cr.x + 12, cr.y + 10))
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
                    pygame.draw.rect(surf, tk.color, (cr.x + 16, ty + 28, int(bar_w * tk.progress), 8), border_radius=3)
                    surf.blit(self.font_xs.render("R-Click: Preempt", True, self.C["muted"]), (cr.x + 16, ty + 40))
                    ty += 64

            if cr.collidepoint(mpos):
                self.tooltip_lines = [
                    f"Core #{i + 1} | Temp: {core.temp:.1f}°C | Load: {core.load_pct:.0f}%",
                    f"Power: {core.watts:.1f}W | Clock Factor: {thr:.2f}x",
                    "Left-Click / Drop: Assign selected/dragged task",
                    "Right-Click: Preempt running task back to queue",
                ]

        # Ready Queue panel
        q_rect = pygame.Rect(822, 68, 444, 344)
        pygame.draw.rect(surf, self.C["panel"], q_rect, border_radius=6)
        pygame.draw.rect(surf, self.C["border"], q_rect, width=1, border_radius=6)
        surf.blit(self.font_md.render(f"READY QUEUE ({len(self.ready_queue)}/10)", True, self.C["text"]), (836, 80))

        qy = 108
        for proc in self.ready_queue[:7]:
            pr = pygame.Rect(834, qy, 420, 36)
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

        # Action & Upgrade buttons
        act_specs = [
            ("fan_boost", f"FAN BOOST [SPACE] ({self.fan_boost_cd:.1f}s)" if self.fan_boost_cd > 0 else "FAN BOOST [SPACE]", 822, 422, 216),
            ("defrag_btn", f"DEFRAG [D] ({self.defrag_cd:.1f}s)" if self.defrag_cd > 0 else f"DEFRAG [D] ({self.fragmented_ram_gb:.1f}GB)", 1050, 422, 216),
            ("kill_btn", "KILL TASK [K]", 822, 464, 444),
        ]
        for key, label, ax, ay, aw in act_specs:
            r = pygame.Rect(ax, ay, aw, 34)
            self.ui_rects[key] = r
            pygame.draw.rect(surf, self.C["panel_alt"], r, border_radius=5)
            pygame.draw.rect(surf, self.C["border"], r, width=1, border_radius=5)
            lt = self.font_xs.render(label, True, self.C["text"])
            surf.blit(lt, lt.get_rect(center=r.center))

        upg_specs = [
            ("up_overclock", f"CLOCK Lv.{self.overclock_lvl} ({75 + self.overclock_lvl * 55}c)", 14, 312, 195),
            ("up_cooling", f"COOL Lv.{self.cooling_lvl} ({70 + self.cooling_lvl * 50}c)", 218, 312, 195),
            ("up_ram", f"RAM Lv.{self.ram_lvl} ({85 + self.ram_lvl * 60}c)", 422, 312, 195),
            ("up_psu", f"PSU Lv.{self.psu_lvl} ({80 + self.psu_lvl * 65}c)", 626, 312, 182),
        ]
        for key, label, ux, uy, uw in upg_specs:
            r = pygame.Rect(ux, uy, uw, 34)
            self.ui_rects[key] = r
            pygame.draw.rect(surf, self.C["panel"], r, border_radius=5)
            pygame.draw.rect(surf, self.C["accent"], r, width=1, border_radius=5)
            lt = self.font_xs.render(label, True, self.C["text"])
            surf.blit(lt, lt.get_rect(center=r.center))

        # Sparklines panel
        g_panel = pygame.Rect(14, 356, 794, 152)
        pygame.draw.rect(surf, self.C["panel"], g_panel, border_radius=6)
        pygame.draw.rect(surf, self.C["border"], g_panel, width=1, border_radius=6)
        self._draw_sparkline(surf, pygame.Rect(28, 372, 180, 120), self.hist_cpu, 100.0, "CPU %", self.C["accent"])
        self._draw_sparkline(surf, pygame.Rect(222, 372, 180, 120), self.hist_temp, 110.0, "MAX °C", self.C["bad"])
        self._draw_sparkline(surf, pygame.Rect(416, 372, 180, 120), self.hist_ram, 100.0, "RAM %", self.C["accent_2"])
        self._draw_sparkline(surf, pygame.Rect(610, 372, 184, 120), self.hist_stab, 100.0, "STAB %", self.C["good"])

        # Event Log panel
        l_panel = pygame.Rect(14, 518, SCREEN_W - 28, 228)
        pygame.draw.rect(surf, self.C["panel"], l_panel, border_radius=6)
        pygame.draw.rect(surf, self.C["border"], l_panel, width=1, border_radius=6)
        surf.blit(self.font_md.render("SYSTEM EVENT LOG", True, self.C["text"]), (28, 528))

        for idx, flt in enumerate(["ALL", "INFO", "WARN", "ERR", "SEC"]):
            fr = pygame.Rect(210 + idx * 62, 525, 56, 22)
            self.ui_rects[f"logflt_{flt}"] = fr
            active = self.log_filter == flt
            pygame.draw.rect(surf, self.C["accent"] if active else self.C["panel_alt"], fr, border_radius=4)
            ft = self.font_xs.render(flt, True, (10, 14, 22) if active else self.C["text"])
            surf.blit(ft, ft.get_rect(center=fr.center))

        clr_r = pygame.Rect(SCREEN_W - 118, 525, 92, 22)
        self.ui_rects["log_clear"] = clr_r
        pygame.draw.rect(surf, self.C["panel_alt"], clr_r, border_radius=4)
        pygame.draw.rect(surf, self.C["border"], clr_r, width=1, border_radius=4)
        ct = self.font_xs.render("CLEAR LOG", True, self.C["muted"])
        surf.blit(ct, ct.get_rect(center=clr_r.center))

        filtered = [item for item in self.logs if self.log_filter == "ALL" or item[0] == self.log_filter]
        ly = l_panel.y + 56
        for _, msg, col in filtered[-7:]:
            surf.blit(self.font_xs.render(msg, True, col), (28, ly))
            ly += 22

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
        title_r = pygame.Rect(box.x + 65, box.y + 402, 410, 44)
        self.ui_rects["resume"] = res_r
        self.ui_rects["check_updates"] = upd_r
        self.ui_rects["to_title"] = title_r

        pygame.draw.rect(surf, self.C["good"], res_r, border_radius=6)
        rt = self.font_md.render("RESUME", True, (10, 14, 22))
        surf.blit(rt, rt.get_rect(center=res_r.center))

        pygame.draw.rect(surf, self.C["accent_2"], upd_r, border_radius=6)
        ut = self.font_xs.render("CHECK UPDATES", True, self.C["text"])
        surf.blit(ut, ut.get_rect(center=upd_r.center))

        pygame.draw.rect(surf, self.C["panel_alt"], title_r, border_radius=6)
        pygame.draw.rect(surf, self.C["border"], title_r, width=1, border_radius=6)
        tt = self.font_sm.render("RETURN TO TITLE SCREEN", True, self.C["warn"])
        surf.blit(tt, tt.get_rect(center=title_r.center))

    def render_updater_overlay(self, surf: pygame.Surface, mpos: Tuple[int, int]) -> None:
        snap = self.updater.snapshot()
        dim = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        dim.fill((5, 8, 12, 200))
        surf.blit(dim, (0, 0))

        box = pygame.Rect(SCREEN_W // 2 - 330, 185, 660, 350)
        pygame.draw.rect(surf, self.C["panel"], box, border_radius=8)
        pygame.draw.rect(surf, self.C["warn"] if snap["warning_banner"] else self.C["accent"], box, width=2, border_radius=8)

        surf.blit(self.font_lg.render("SYSTEM AUTO-UPDATER", True, self.C["accent"]), (box.x + 24, box.y + 22))
        surf.blit(self.font_sm.render(f"Status: {snap['status']}  |  Local: v{APP_VERSION}", True, self.C["muted"]), (box.x + 24, box.y + 52))

        if snap["warning_banner"]:
            warn_box = pygame.Rect(box.x + 24, box.y + 76, box.w - 48, 28)
            pygame.draw.rect(surf, (58, 38, 10), warn_box, border_radius=4)
            pygame.draw.rect(surf, self.C["warn"], warn_box, width=1, border_radius=4)
            surf.blit(
                self.font_xs.render(f"WARNING: {str(snap['warning_banner'])[:78]}", True, self.C["warn"]),
                (warn_box.x + 10, warn_box.y + 7),
            )
            surf.blit(self.font_xs.render(str(snap["message"])[:86], True, self.C["text"]), (box.x + 24, box.y + 110))
        else:
            surf.blit(self.font_sm.render(str(snap["message"])[:82], True, self.C["text"]), (box.x + 24, box.y + 84))

        prog_bar = pygame.Rect(box.x + 24, box.y + 136, box.w - 48, 18)
        pygame.draw.rect(surf, self.C["bg"], prog_bar, border_radius=4)
        prog_w = int(prog_bar.w * float(snap["progress"]))
        if prog_w > 0:
            bar_col = self.C["warn"] if snap["warning_banner"] and snap["status"] != "READY_RESTART" else self.C["good"]
            pygame.draw.rect(surf, bar_col, (prog_bar.x, prog_bar.y, prog_w, prog_bar.h), border_radius=4)

        if snap["release_notes"]:
            surf.blit(self.font_xs.render(f"Notes: {str(snap['release_notes'])[:82]}", True, self.C["accent_2"]), (box.x + 24, box.y + 164))

        st = str(snap["status"])
        if st in ("AVAILABLE", "DEGRADING"):
            act_r = pygame.Rect(box.x + 24, box.y + 226, 260, 46)
            self.ui_rects["upd_install"] = act_r
            btn_col = self.C["warn"] if st == "DEGRADING" else self.C["good"]
            btn_lbl = "DEGRADE NOW" if st == "DEGRADING" else "DOWNLOAD & VERIFY"
            pygame.draw.rect(surf, btn_col, act_r, border_radius=6)
            at = self.font_sm.render(btn_lbl, True, (10, 14, 22))
            surf.blit(at, at.get_rect(center=act_r.center))
        elif st == "READY_RESTART":
            act_r = pygame.Rect(box.x + 24, box.y + 226, 260, 46)
            self.ui_rects["upd_restart"] = act_r
            pygame.draw.rect(surf, self.C["accent"], act_r, border_radius=6)
            at = self.font_sm.render("RESTART NOW", True, (10, 14, 22))
            surf.blit(at, at.get_rect(center=act_r.center))
        else:
            act_r = pygame.Rect(box.x + 24, box.y + 226, 260, 46)
            self.ui_rects["upd_recheck"] = act_r
            pygame.draw.rect(surf, self.C["panel_alt"], act_r, border_radius=6)
            pygame.draw.rect(surf, self.C["accent"], act_r, width=1, border_radius=6)
            at = self.font_sm.render("RE-CHECK NOW", True, self.C["text"])
            surf.blit(at, at.get_rect(center=act_r.center))

        close_r = pygame.Rect(box.right - 220, box.y + 226, 196, 46)
        self.ui_rects["upd_close"] = close_r
        pygame.draw.rect(surf, self.C["panel_alt"], close_r, border_radius=6)
        pygame.draw.rect(surf, self.C["border"], close_r, width=1, border_radius=6)
        ct = self.font_md.render("CLOSE OVERLAY", True, self.C["text"])
        surf.blit(ct, ct.get_rect(center=close_r.center))

    def render_antivirus_minigame(self, surf: pygame.Surface, mpos: Tuple[int, int]) -> None:
        """Render the internal Antivirus rocket shooter mini-game."""
        surf.fill((12, 8, 20))
        grid_col = (28, 18, 46)
        for gx in range(0, SCREEN_W, 64):
            pygame.draw.line(surf, grid_col, (gx, 56), (gx, SCREEN_H), 1)
        for gy in range(56, SCREEN_H, 64):
            pygame.draw.line(surf, grid_col, (0, gy), (SCREEN_W, gy), 1)

        hdr = pygame.Rect(14, 10, SCREEN_W - 28, 46)
        pygame.draw.rect(surf, (24, 15, 38), hdr, border_radius=6)
        pygame.draw.rect(surf, (168, 78, 245), hdr, width=1, border_radius=6)
        surf.blit(self.font_lg.render("ANTIVIRUS INTERCEPTOR // SECTOR PURGE", True, (214, 130, 255)), (26, 22))
        counter_col = self.C["good"] if self.av_kills >= self.av_target_kills else (235, 145, 255)
        surf.blit(
            self.font_md.render(f"Purple Targets Destroyed: {self.av_kills} / {self.av_target_kills}", True, counter_col),
            (540, 24),
        )

        ret_btn = pygame.Rect(SCREEN_W - 210, 16, 184, 34)
        self.ui_rects["av_return"] = ret_btn
        pygame.draw.rect(surf, (38, 24, 56), ret_btn, border_radius=5)
        pygame.draw.rect(surf, (195, 110, 255), ret_btn, width=1, border_radius=5)
        rt = self.font_xs.render("RETURN TO SYSTEM [ESC]", True, (238, 205, 255))
        surf.blit(rt, rt.get_rect(center=ret_btn.center))

        surf.blit(
            self.font_xs.render("MOVE: [WASD / ARROWS]   FIRE BLASTER: [SPACE / LEFT-CLICK]   ABORT: [ESC]", True, self.C["muted"]),
            (26, SCREEN_H - 26),
        )

        for lz in self.av_lasers:
            ang = math.atan2(lz.vy, lz.vx)
            x2 = lz.x - math.cos(ang) * 18
            y2 = lz.y - math.sin(ang) * 18
            pygame.draw.line(surf, (96, 245, 255), (lz.x, lz.y), (x2, y2), 4)

        for en in self.av_enemies:
            pulse = 1.0 + 0.10 * math.sin(en.phase * 1.4)
            rad = int(en.radius * pulse)
            aura_col = (95, 28, 140) if en.hit_flash <= 0 else (255, 220, 255)
            core_col = (182, 64, 245) if en.hit_flash <= 0 else (255, 255, 255)
            pygame.draw.circle(surf, aura_col, (int(en.x), int(en.y)), rad + 8)
            pygame.draw.circle(surf, core_col, (int(en.x), int(en.y)), rad)
            pygame.draw.circle(surf, (238, 175, 255), (int(en.x), int(en.y)), max(5, rad // 2), width=2)
            for k in range(4):
                sa = en.phase * 0.5 + k * (math.pi / 2.0)
                sx = en.x + math.cos(sa) * (rad + 11)
                sy = en.y + math.sin(sa) * (rad + 11)
                pygame.draw.circle(surf, (215, 110, 255), (int(sx), int(sy)), 4)

        rx, ry = self.av_rocket_x, self.av_rocket_y
        flame_len = 12 + random.uniform(0, 10) + math.hypot(self.av_rocket_vx, self.av_rocket_vy) * 0.02
        flame_pts = [(rx - 7, ry + 16), (rx + 7, ry + 16), (rx, ry + 16 + flame_len)]
        pygame.draw.polygon(surf, (255, 155, 55), flame_pts)
        hull_pts = [(rx, ry - 22), (rx - 16, ry + 15), (rx, ry + 9), (rx + 16, ry + 15)]
        pygame.draw.polygon(surf, (76, 224, 255), hull_pts)
        pygame.draw.polygon(surf, (225, 248, 255), hull_pts, width=2)
        pygame.draw.circle(surf, (255, 240, 140), (int(rx), int(ry - 3)), 5)

        for pt in self.particles:
            pygame.draw.circle(surf, pt.color, (int(pt.x), int(pt.y)), int(pt.size))
        for pop in self.popups:
            ps = self.font_md.render(pop.text, True, pop.color)
            surf.blit(ps, ps.get_rect(center=(int(pop.x), int(pop.y))))

        if self.av_victory_timer > 0.0:
            ban = pygame.Rect(SCREEN_W // 2 - 280, SCREEN_H // 2 - 64, 560, 128)
            pygame.draw.rect(surf, (20, 36, 32), ban, border_radius=8)
            pygame.draw.rect(surf, self.C["good"], ban, width=2, border_radius=8)
            vt = self.font_xl.render("VIRUS PURGED: 5/5", True, self.C["good"])
            st = self.font_md.render(
                f"Returning to system in {self.av_victory_timer:.1f}s (+140 CYC, -8.5°C, +12% STAB)...",
                True,
                self.C["text"],
            )
            surf.blit(vt, vt.get_rect(center=(ban.centerx, ban.centery - 18)))
            surf.blit(st, st.get_rect(center=(ban.centerx, ban.centery + 22)))

    def render_bsod(self, surf: pygame.Surface) -> None:
        surf.fill((14, 58, 138))
        surf.blit(self.font_xl.render(":(  KERNEL PANIC // SYSTEM HALTED", True, (255, 255, 255)), (72, 74))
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
                    for i in range(len(self.cores)):
                        cr = self.ui_rects.get(f"core_{i}")
                        if cr and cr.collidepoint(pos):
                            self.assign_proc_to_core(dropped_proc, i)
                            break

        return True

    def _handle_right_click(self, pos: Tuple[int, int]) -> None:
        for i in range(len(self.cores)):
            cr = self.ui_rects.get(f"core_{i}")
            if cr and cr.collidepoint(pos):
                self.preempt_core_task(i, 0)
                return

    def _handle_left_click(self, pos: Tuple[int, int]) -> None:
        if self.screen_state == "BOOT":
            self.screen_state = "TITLE"
            return

        if self.updater.snapshot()["overlay_open"]:
            if "upd_close" in self.ui_rects and self.ui_rects["upd_close"].collidepoint(pos):
                with self.updater.lock:
                    self.updater.overlay_open = False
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
            if "bsod_reboot" in self.ui_rects and self.ui_rects["bsod_reboot"].collidepoint(pos):
                self.init_run_state()
                self.screen_state = "PLAYING"
            elif "bsod_title" in self.ui_rects and self.ui_rects["bsod_title"].collidepoint(pos):
                self.screen_state = "TITLE"
            return

        for key, rect in self.ui_rects.items():
            if not rect.collidepoint(pos):
                continue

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
