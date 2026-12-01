import hashlib
import io
import json
import math
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pygame


# ==============================================================================
# VERSIONING, META SAVE PATHS & COLOR THEMES
# ==============================================================================
APP_VERSION = "3.1.0"
APP_TITLE = "SILICON OVERLOAD // CPU SIM"
REMOTE_MANIFEST_URL = "https://raw.githubusercontent.com/mudinda-games/silicon-overload/refs/heads/main/main/version.json"

BASE_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
SAVE_FILE_PATH = BASE_DIR / "save_data.json"

SCREEN_W, SCREEN_H = 1320, 800
FPS = 60

THEMES: Dict[str, Dict[str, Tuple[int, int, int]]] = {
    "CYBER CYAN": {
        "bg": (10, 14, 21),
        "panel": (16, 22, 33),
        "panel_alt": (22, 30, 45),
        "border": (44, 58, 82),
        "accent": (56, 217, 245),
        "accent_alt": (74, 158, 255),
        "good": (64, 224, 128),
        "warn": (245, 197, 66),
        "bad": (245, 74, 88),
        "text": (228, 238, 250),
        "muted": (132, 150, 176),
        "dim": (78, 92, 114),
    },
    "GREEN CRT": {
        "bg": (6, 14, 8),
        "panel": (10, 22, 13),
        "panel_alt": (14, 32, 19),
        "border": (32, 82, 46),
        "accent": (72, 255, 128),
        "accent_alt": (46, 204, 102),
        "good": (110, 255, 145),
        "warn": (220, 235, 75),
        "bad": (255, 86, 86),
        "text": (205, 255, 218),
        "muted": (112, 178, 130),
        "dim": (58, 104, 70),
    },
    "AMBER TERMINAL": {
        "bg": (18, 12, 6),
        "panel": (28, 19, 10),
        "panel_alt": (38, 26, 14),
        "border": (88, 60, 28),
        "accent": (255, 184, 56),
        "accent_alt": (255, 138, 48),
        "good": (156, 230, 92),
        "warn": (255, 214, 74),
        "bad": (255, 82, 72),
        "text": (255, 234, 196),
        "muted": (184, 146, 98),
        "dim": (112, 84, 52),
    },
    "ARCTIC FROST": {
        "bg": (16, 21, 30),
        "panel": (24, 31, 44),
        "panel_alt": (32, 41, 58),
        "border": (68, 86, 116),
        "accent": (148, 226, 255),
        "accent_alt": (180, 168, 255),
        "good": (114, 240, 186),
        "warn": (255, 212, 112),
        "bad": (255, 108, 124),
        "text": (242, 247, 255),
        "muted": (162, 178, 204),
        "dim": (98, 112, 138),
    },
}

DIFFICULTIES: Dict[str, Dict[str, Any]] = {
    "ECO MODE": {
        "spawn_mult": 1.28,
        "heat_mult": 0.80,
        "deadline_mult": 1.25,
        "score_mult": 0.85,
        "desc": "Relaxed thermal load & generous deadlines.",
    },
    "WORKSTATION": {
        "spawn_mult": 1.00,
        "heat_mult": 1.00,
        "deadline_mult": 1.00,
        "score_mult": 1.00,
        "desc": "Balanced daily workstation + 9-to-5 rush.",
    },
    "OVERCLOCK RAGE": {
        "spawn_mult": 0.78,
        "heat_mult": 1.24,
        "deadline_mult": 0.85,
        "score_mult": 1.35,
        "desc": "Hot silicon, fast queues, +35% cycle yield.",
    },
    "ZERO-DAY CHAOS": {
        "spawn_mult": 0.64,
        "heat_mult": 1.38,
        "deadline_mult": 0.76,
        "score_mult": 1.75,
        "desc": "Relentless malware raids & extreme thermal stress.",
    },
}

BSOD_BLUE = (12, 74, 166)


# ==============================================================================
# 1. AUTOMATIC UPDATING SYSTEM (PYTHON STDLIB + THREADED UI OVERLAY)
# ==============================================================================
class AutoUpdater:
    """
    Checks for updates via Git (`git pull` if inside a repository) or via a
    remote JSON manifest (`version`, `url`, `sha256`, `notes`), downloads safely
    to a temporary file, verifies SHA-256 integrity, backs up the current script,
    replaces atomically, and triggers `os.execv` restart on user confirmation.
    """

    def __init__(self, current_version: str, manifest_url: str) -> None:
        self.current_version = current_version
        self.manifest_url = manifest_url
        self.state = "IDLE"  # IDLE | CHECKING | UP_TO_DATE | AVAILABLE | DOWNLOADING | READY_RESTART | ERROR
        self.message = f"Current build v{current_version}"
        self.remote_version = current_version
        self.release_notes = ""
        self.download_url = ""
        self.expected_sha256 = ""
        self.progress = 0.0
        self.overlay_visible = False
        self._lock = threading.Lock()

    def _set_status(self, state: str, msg: str, progress: Optional[float] = None) -> None:
        with self._lock:
            self.state = state
            self.message = msg
            if progress is not None:
                self.progress = max(0.0, min(1.0, progress))

    @staticmethod
    def _parse_ver(v: str) -> Tuple[int, ...]:
        parts = []
        for token in v.strip().lstrip("vV").split("."):
            digits = "".join(ch for ch in token if ch.isdigit())
            parts.append(int(digits) if digits else 0)
        return tuple(parts or [0])

    def start_check(self, open_overlay: bool = True) -> None:
        with self._lock:
            if self.state in ("CHECKING", "DOWNLOADING"):
                self.overlay_visible = True
                return
            self.overlay_visible = open_overlay
            self.state = "CHECKING"
            self.message = "Checking Git repo & remote update server..."
            self.progress = 0.15

        t = threading.Thread(target=self._check_worker, daemon=True)
        t.start()

    def _check_worker(self) -> None:
        # Strategy A: Check if running from source inside a Git repository
        if not getattr(sys, "frozen", False) and (BASE_DIR / ".git").exists():
            try:
                subprocess.run(
                    ["git", "fetch", "--quiet"],
                    cwd=str(BASE_DIR),
                    timeout=4.0,
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                status_out = subprocess.check_output(
                    ["git", "status", "-uno"],
                    cwd=str(BASE_DIR),
                    timeout=3.0,
                    text=True,
                )
                if "behind" in status_out.lower():
                    self.remote_version = "git-latest"
                    self.release_notes = "New commits detected on remote Git branch."
                    self.download_url = "GIT_PULL"
                    self._set_status(
                        "AVAILABLE",
                        "Git update available! Click 'Install Update' to pull & restart.",
                        1.0,
                    )
                    return
                self._set_status("UP_TO_DATE", f"Git repository is up to date (v{self.current_version}).", 1.0)
                return
            except Exception:
                # Fall through gracefully to HTTPS JSON manifest check
                pass

        # Strategy B: HTTPS JSON Manifest check
        try:
            req = urllib.request.Request(
                self.manifest_url,
                headers={"User-Agent": f"SiliconOverload-Updater/{self.current_version}"},
            )
            with urllib.request.urlopen(req, timeout=4.5) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw)
            r_ver = str(data.get("version", self.current_version))
            self.remote_version = r_ver
            self.download_url = str(data.get("url", ""))
            self.expected_sha256 = str(data.get("sha256", "")).strip().lower()
            self.release_notes = str(data.get("notes", "Performance & stability improvements."))

            if self._parse_ver(r_ver) > self._parse_ver(self.current_version) and self.download_url:
                self._set_status(
                    "AVAILABLE",
                    f"Update v{r_ver} found! Ready to download & verify.",
                    1.0,
                )
            else:
                self._set_status("UP_TO_DATE", f"You are running the latest version (v{self.current_version}).", 1.0)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                self._set_status("ERROR", f"Update server rate-limited (HTTP {e.code}). Using local v{self.current_version}.", 0.0)
            elif e.code == 404:
                self._set_status("UP_TO_DATE", f"No remote patch published yet (Local v{self.current_version}).", 1.0)
            else:
                self._set_status("ERROR", f"Update check failed (HTTP {e.code}). Offline fallback active.", 0.0)
        except Exception:
            self._set_status("ERROR", f"Offline or update server unreachable. Running v{self.current_version}.", 0.0)

    def start_install(self) -> None:
        with self._lock:
            if self.state != "AVAILABLE":
                return
            self.state = "DOWNLOADING"
            self.message = "Downloading update package to secure temp file..."
            self.progress = 0.25

        t = threading.Thread(target=self._install_worker, daemon=True)
        t.start()

    def _install_worker(self) -> None:
        if getattr(sys, "frozen", False):
            self._set_status(
                "ERROR",
                "Packaged .exe cannot overwrite itself while running. Download new Setup.exe from release page.",
                0.0,
            )
            return

        target_script = Path(__file__).resolve()
        backup_script = target_script.with_suffix(".py.bak")

        # Git pull installation path
        if self.download_url == "GIT_PULL":
            try:
                shutil.copy2(target_script, backup_script)
                subprocess.run(["git", "pull", "--ff-only"], cwd=str(BASE_DIR), timeout=12.0, check=True)
                self._set_status("READY_RESTART", "Git pull succeeded! Backup saved. Restart to apply.", 1.0)
            except Exception as exc:
                self._set_status("ERROR", f"Git pull failed: {exc}", 0.0)
            return

        # HTTPS download + SHA-256 verification + atomic swap
        tmp_path: Optional[Path] = None
        try:
            req = urllib.request.Request(
                self.download_url,
                headers={"User-Agent": f"SiliconOverload-Updater/{self.current_version}"},
            )
            with urllib.request.urlopen(req, timeout=12.0) as resp:
                total_bytes = int(resp.headers.get("Content-Length", "0") or 0)
                hasher = hashlib.sha256()
                downloaded = 0
                with tempfile.NamedTemporaryFile(delete=False, suffix=".py.tmp", dir=str(BASE_DIR)) as tf:
                    tmp_path = Path(tf.name)
                    while True:
                        chunk = resp.read(16384)
                        if not chunk:
                            break
                        tf.write(chunk)
                        hasher.update(chunk)
                        downloaded += len(chunk)
                        if total_bytes > 0:
                            self._set_status(
                                "DOWNLOADING",
                                f"Downloading v{self.remote_version}... ({downloaded // 1024} KB)",
                                0.25 + 0.55 * (downloaded / total_bytes),
                            )

            self._set_status("DOWNLOADING", "Verifying SHA-256 checksum integrity...", 0.88)
            digest = hasher.hexdigest().lower()
            if self.expected_sha256 and digest != self.expected_sha256:
                if tmp_path and tmp_path.exists():
                    tmp_path.unlink(missing_ok=True)
                self._set_status("ERROR", "Integrity check failed (SHA-256 mismatch)! Update aborted.", 0.0)
                return

            # Basic syntax sanity check before replacing live Python script
            source_text = tmp_path.read_text(encoding="utf-8")
            compile(source_text, str(target_script), "exec")

            shutil.copy2(target_script, backup_script)
            os.replace(str(tmp_path), str(target_script))
            self._set_status(
                "READY_RESTART",
                f"v{self.remote_version} verified & installed! Backup at {backup_script.name}.",
                1.0,
            )
        except Exception as exc:
            if tmp_path and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            self._set_status("ERROR", f"Update failed safely (original untouched): {exc}", 0.0)

    def restart_application(self) -> None:
        pygame.quit()
        os.execv(sys.executable, [sys.executable] + sys.argv)


# ==============================================================================
# META PROGRESSION & PERSISTENT SAVE DATA (FEATURE 15)
# ==============================================================================
def load_meta_save() -> Dict[str, Any]:
    default_data = {
        "best_uptime": 0.0,
        "high_score": 0,
        "total_processes": 0,
        "total_runs": 0,
        "theme": "CYBER CYAN",
        "difficulty": "WORKSTATION",
        "sfx": True,
        "ambience": True,
        "shake": True,
        "show_fps": True,
        "resolution_idx": 0,
        "perks": {
            "starting_cycles": 0,  # +40 starting cycles per level (max 3)
            "heatsink_base": 0,    # -1.5°C starting ambient per level (max 3)
            "ram_prealloc": 0,     # +4 GB virtual swap per level (max 3)
        },
    }
    if SAVE_FILE_PATH.is_file():
        try:
            loaded = json.loads(SAVE_FILE_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                default_data.update({k: v for k, v in loaded.items() if k != "perks"})
                if isinstance(loaded.get("perks"), dict):
                    default_data["perks"].update(loaded["perks"])
        except Exception:
            pass
    return default_data


def write_meta_save(data: Dict[str, Any]) -> None:
    try:
        SAVE_FILE_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass


# ==============================================================================
# HOST PC APP DISCOVERY (TOP 30 RECENTLY USED & INSTALLED APPS)
# ==============================================================================
def discover_host_apps(limit: int = 30) -> Tuple[List[str], List[str]]:
    recent_scored: Dict[str, float] = {}
    all_apps: set = set()

    ignore_stems = {
        "uninstall", "setup", "update", "updater", "helper", "crashhandler",
        "python", "conhost", "svchost", "runtimebroker", "dllhost", "cmd",
        "powershell", "explorer", "searchhost", "startmenuexperiencehost",
    }

    def clean_exe_name(raw_name: str) -> Optional[str]:
        stem = Path(raw_name).stem.strip()
        if not stem or len(stem) < 2:
            return None
        low = stem.lower()
        if any(bad == low or low.startswith("unins") for bad in ignore_stems):
            return None
        safe = "".join(ch if (ch.isalnum() or ch in "._- ") else "_" for ch in stem).strip().replace(" ", "_")
        return f"{safe}.exe" if safe else None

    appdata = os.environ.get("APPDATA", "")
    if appdata:
        recent_dir = Path(appdata) / "Microsoft" / "Windows" / "Recent"
        if recent_dir.is_dir():
            try:
                for entry in recent_dir.iterdir():
                    try:
                        st = entry.stat()
                        exe = clean_exe_name(entry.stem)
                        if exe:
                            recent_scored[exe] = max(recent_scored.get(exe, 0.0), st.st_mtime)
                            all_apps.add(exe)
                    except OSError:
                        continue
            except OSError:
                pass

    try:
        if os.name == "nt":
            out = subprocess.check_output(
                ["tasklist", "/FO", "CSV", "/NH"],
                stderr=subprocess.DEVNULL,
                timeout=1.0,
                text=True,
            )
            now_ts = time.time()
            for line in out.splitlines():
                parts = [p.strip('"') for p in line.split('","')]
                if parts and parts[0].lower().endswith(".exe"):
                    exe = clean_exe_name(parts[0])
                    if exe:
                        recent_scored[exe] = max(recent_scored.get(exe, 0.0), now_ts)
                        all_apps.add(exe)
    except Exception:
        pass

    fallback_apps = [
        "chrome.exe", "discord.exe", "roblox.exe", "vscode.exe", "spotify.exe",
        "steam.exe", "obs64.exe", "epicgameslauncher.exe", "blender.exe", "vlc.exe",
        "winword.exe", "excel.exe", "teams.exe", "zoom.exe", "slack.exe",
        "photoshop.exe", "premiere_pro.exe", "notion.exe", "telegram.exe", "whatsapp.exe",
        "brave.exe", "firefox.exe", "minecraft.exe", "valorant.exe", "nvidia_overlay.exe",
        "7zFM.exe", "notepad++.exe", "docker_desktop.exe", "github_desktop.exe", "audacity.exe",
    ]
    for idx, fb in enumerate(fallback_apps):
        all_apps.add(fb)
        recent_scored.setdefault(fb, float(idx))

    sorted_recent = sorted(recent_scored.items(), key=lambda kv: kv[1], reverse=True)
    return [name for name, _ in sorted_recent[:limit]], sorted(all_apps)


TOP_30_RECENT_APPS, ALL_PC_APPS = discover_host_apps(30)


# ==============================================================================
# 12. PROCEDURAL CHIPTUNE / SYNTH AUDIO ENGINE + AMBIENT HUM
# ==============================================================================
class SynthAudio:
    def __init__(self, sfx_enabled: bool = True, ambience_enabled: bool = True) -> None:
        self.sfx_enabled = sfx_enabled
        self.ambience_enabled = ambience_enabled
        self.available = False
        self.sounds: Dict[str, pygame.mixer.Sound] = {}
        self.ambience_channel: Optional[pygame.mixer.Channel] = None
        try:
            pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
            self.available = True
            self._build_bank()
        except Exception:
            self.available = False

    def _make_tone(
        self,
        f0: float,
        f1: float,
        dur: float,
        vol: float = 0.20,
        wave_type: str = "square",
        loop_seamless: bool = False,
    ) -> pygame.mixer.Sound:
        sr = 22050
        n = max(1, int(sr * dur))
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            frames = bytearray()
            phase = 0.0
            for i in range(n):
                t = i / n
                freq = f0 + (f1 - f0) * t
                phase += (2.0 * math.pi * freq) / sr
                env = 1.0 if loop_seamless else (1.0 - t) ** 1.35
                if wave_type == "square":
                    raw = 1.0 if math.sin(phase) >= 0 else -1.0
                elif wave_type == "noise":
                    raw = random.uniform(-1.0, 1.0)
                elif wave_type == "hum":
                    raw = 0.65 * math.sin(phase) + 0.35 * math.sin(phase * 2.0)
                else:
                    raw = math.sin(phase)
                val = int(max(-32767, min(32767, raw * env * vol * 32767)))
                frames.extend(struct.pack("<h", val))
            wf.writeframes(bytes(frames))
        buf.seek(0)
        return pygame.mixer.Sound(file=buf)

    def _build_bank(self) -> None:
        self.sounds["select"] = self._make_tone(560, 720, 0.05, 0.14, "sine")
        self.sounds["assign"] = self._make_tone(340, 640, 0.08, 0.18, "square")
        self.sounds["preempt"] = self._make_tone(480, 290, 0.09, 0.17, "square")
        self.sounds["complete"] = self._make_tone(520, 920, 0.13, 0.19, "sine")
        self.sounds["chain"] = self._make_tone(640, 1180, 0.18, 0.21, "sine")
        self.sounds["kill"] = self._make_tone(240, 90, 0.13, 0.22, "square")
        self.sounds["fan"] = self._make_tone(190, 440, 0.34, 0.20, "noise")
        self.sounds["defrag"] = self._make_tone(320, 760, 0.24, 0.18, "sine")
        self.sounds["upgrade"] = self._make_tone(440, 990, 0.20, 0.20, "sine")
        self.sounds["alert"] = self._make_tone(820, 520, 0.16, 0.20, "square")
        self.sounds["boot"] = self._make_tone(220, 660, 0.16, 0.14, "sine")
        self.sounds["bsod"] = self._make_tone(180, 52, 0.65, 0.26, "square")
        self.sounds["hum"] = self._make_tone(62.0, 62.0, 1.0, 0.045, "hum", loop_seamless=True)

    def play(self, name: str) -> None:
        if self.sfx_enabled and self.available and name in self.sounds:
            self.sounds[name].play()

    def sync_ambience(self, active: bool) -> None:
        if not self.available or "hum" not in self.sounds:
            return
        should_play = active and self.ambience_enabled
        if should_play:
            if self.ambience_channel is None or not self.ambience_channel.get_busy():
                self.ambience_channel = self.sounds["hum"].play(loops=-1)
        else:
            if self.ambience_channel is not None and self.ambience_channel.get_busy():
                self.ambience_channel.stop()


# ==============================================================================
# PROCESS CATALOG, BOSS EVENTS & DATA MODELS
# ==============================================================================
PROCESS_CATALOG = {
    "SYSTEM": {
        "color": (245, 74, 88),
        "badge": "SYS",
        "names": ["ntoskrnl.exe", "csrss.exe", "lsass.exe", "irq_handler.sys", "hal_timer.sys", "dwm.exe"],
        "work_range": (2.8, 4.6),
        "ram_range": (0.8, 1.4),
        "heat_rate": 4.6,
        "watts": 25.0,
        "deadline_range": (14.0, 20.0),
        "reward_base": 50,
        "kill_penalty": 14.0,
        "timeout_penalty": 16.0,
    },
    "USER": {
        "color": (74, 158, 255),
        "badge": "APP",
        "names": TOP_30_RECENT_APPS,
        "work_range": (3.8, 6.8),
        "ram_range": (1.1, 2.6),
        "heat_rate": 3.9,
        "watts": 22.0,
        "deadline_range": (20.0, 30.0),
        "reward_base": 62,
        "kill_penalty": 3.0,
        "timeout_penalty": 8.0,
    },
    "BACKGROUND": {
        "color": (245, 197, 66),
        "badge": "BG ",
        "names": ALL_PC_APPS,
        "work_range": (3.5, 6.2),
        "ram_range": (0.8, 1.9),
        "heat_rate": 2.9,
        "watts": 15.0,
        "deadline_range": (24.0, 35.0),
        "reward_base": 32,
        "kill_penalty": 0.0,
        "timeout_penalty": 2.5,
    },
    "MALWARE": {
        "color": (226, 78, 245),
        "badge": "MAL",
        "names": ["cryptominer_x64.exe", "trojan_dropper.bin", "mem_leaker.dll", "rootkit_hook.sys"],
        "work_range": (3.4, 5.4),
        "ram_range": (1.3, 2.3),
        "heat_rate": 8.0,
        "watts": 35.0,
        "deadline_range": (12.0, 17.0),
        "reward_base": 95,
        "kill_penalty": 0.0,
        "timeout_penalty": 18.0,
    },
    "BOSS": {
        "color": (168, 112, 255),
        "badge": "CPU",
        "names": ["UE5_ShaderStorm.exe", "WinPatch_Tuesday.exe", "Export_4K_Batch.exe", "LLM_70B_Infer.exe"],
        "work_range": (8.5, 12.5),
        "ram_range": (2.8, 4.4),
        "heat_rate": 7.0,
        "watts": 42.0,
        "deadline_range": (28.0, 38.0),
        "reward_base": 180,
        "kill_penalty": 9.0,
        "timeout_penalty": 20.0,
    },
}

BOSS_EVENTS = [
    ("SHADER COMPILATION STORM", "BOSS", 3, "Massive GPU/CPU shader compile burst!"),
    ("WINDOWS PATCH TUESDAY", "SYSTEM", 4, "Critical kernel servicing stack flood!"),
    ("4K BATCH VIDEO EXPORT", "USER", 4, "Heavy studio render & app pipeline!"),
    ("ZERO-DAY TROJAN SWARM", "MALWARE", 4, "Rogue memory-leaking threads detected!"),
]


@dataclass
class ProcessTask:
    pid: int
    name: str
    kind: str
    work_total: float
    work_done: float = 0.0
    ram_gb: float = 1.0
    heat_rate: float = 4.0
    watts: float = 20.0
    deadline_max: float = 20.0
    deadline_left: float = 20.0
    reward: int = 40
    is_recent_pc: bool = False
    chain_id: Optional[int] = None
    chain_stage: int = 0          # 0=normal, 1=parent, 2=unlocked child
    chain_boosted: bool = False
    context_switch_delay: float = 0.0
    assigned_core: Optional[int] = None
    glitch_seed: float = field(default_factory=lambda: random.uniform(0, 100))

    @property
    def color(self) -> Tuple[int, int, int]:
        return PROCESS_CATALOG[self.kind]["color"]

    @property
    def badge(self) -> str:
        return PROCESS_CATALOG[self.kind]["badge"]

    @property
    def progress(self) -> float:
        return min(1.0, self.work_done / max(0.01, self.work_total))

    @property
    def urgency(self) -> float:
        return max(0.0, min(1.0, self.deadline_left / max(0.01, self.deadline_max)))


@dataclass
class CPUCore:
    index: int
    temp: float = 38.0
    tasks: List[ProcessTask] = field(default_factory=list)
    rect: pygame.Rect = field(default_factory=lambda: pygame.Rect(0, 0, 0, 0))
    clock_ghz: float = 3.8
    throttle_pct: int = 0


@dataclass
class FloatingPopup:
    x: float
    y: float
    text: str
    color: Tuple[int, int, int]
    life: float = 1.15
    max_life: float = 1.15


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    color: Tuple[int, int, int]
    size: float
    life: float = 0.65


# ==============================================================================
# MAIN GAME ENGINE (STATES: BOOT -> TITLE -> PLAYING / PAUSED -> BSOD)
# ==============================================================================
class SiliconOverloadApp:
    RESOLUTIONS = [(1320, 800), (1440, 860), (1600, 940)]

    def __init__(self) -> None:
        pygame.init()
        self.meta = load_meta_save()
        self.theme_name = self.meta.get("theme", "CYBER CYAN")
        if self.theme_name not in THEMES:
            self.theme_name = "CYBER CYAN"
        self.difficulty_name = self.meta.get("difficulty", "WORKSTATION")
        if self.difficulty_name not in DIFFICULTIES:
            self.difficulty_name = "WORKSTATION"

        self.res_idx = int(self.meta.get("resolution_idx", 0)) % len(self.RESOLUTIONS)
        win_w, win_h = self.RESOLUTIONS[self.res_idx]
        self.screen = pygame.display.set_mode((win_w, win_h), pygame.RESIZABLE)
        pygame.display.set_caption(f"{APP_TITLE} v{APP_VERSION}")

        self.clock = pygame.time.Clock()
        self.audio = SynthAudio(
            sfx_enabled=bool(self.meta.get("sfx", True)),
            ambience_enabled=bool(self.meta.get("ambience", True)),
        )
        self.updater = AutoUpdater(APP_VERSION, REMOTE_MANIFEST_URL)

        self.font_xl = pygame.font.SysFont("consolas,dejavusansmono,monospace", 28, bold=True)
        self.font_lg = pygame.font.SysFont("consolas,dejavusansmono,monospace", 18, bold=True)
        self.font_md = pygame.font.SysFont("consolas,dejavusansmono,monospace", 14, bold=True)
        self.font_sm = pygame.font.SysFont("consolas,dejavusansmono,monospace", 12)
        self.font_xs = pygame.font.SysFont("consolas,dejavusansmono,monospace", 11)

        # Boot sequence state (Feature 1)
        self.screen_state = "BOOT"  # BOOT | TITLE | PLAYING | PAUSED | BSOD
        self.boot_timer = 0.0
        self.boot_lines_shown = 0
        self.boot_steps = [
            "BIOS POST v3.0.0-UEFI ........................... [ OK ]",
            f"CPU DETECTED: Quad-Core x86_64 SMT-Ready .......... [ 4 CORES ]",
            f"MEMORY CONTROLLER: Dual-Channel DDR5 + Swap ....... [ OK ]",
            f"THERMAL SENSORS & VRM TELEMETRY ................... [ ONLINE ]",
            f"HOST SCANNER: Indexed {len(TOP_30_RECENT_APPS)} Recent PC Apps .......... [ READY ]",
            "INITIALIZING KERNEL SCHEDULER SUBSYSTEM ........... [ BOOTING ]",
        ]

        # Run silent background update check on startup
        self.updater.start_check(open_overlay=False)

        # Interactive hitboxes
        self.ui_rects: Dict[str, pygame.Rect] = {}
        self.queue_card_rects: List[Tuple[pygame.Rect, ProcessTask]] = []
        self.upgrade_rects: Dict[str, pygame.Rect] = {}
        self.action_rects: Dict[str, pygame.Rect] = {}

        # Drag-and-drop state (Feature 3)
        self.dragging_proc: Optional[ProcessTask] = None
        self.drag_pos: Tuple[int, int] = (0, 0)

        # Visual juice
        self.popups: List[FloatingPopup] = []
        self.particles: List[Particle] = []
        self.tooltip_lines: List[str] = []

        self.init_run_state()

    @property
    def C(self) -> Dict[str, Tuple[int, int, int]]:
        return THEMES[self.theme_name]

    def init_run_state(self) -> None:
        perks = self.meta.get("perks", {})
        diff = DIFFICULTIES[self.difficulty_name]

        self.uptime = 0.0
        self.cycles = 160 + perks.get("starting_cycles", 0) * 45
        self.total_cycles_earned = self.cycles
        self.completed_count = 0
        self.killed_count = 0
        self.peak_temp = 40.0
        self.combo_streak = 0
        self.culprit_process = "None"
        self.crash_reason = ""
        self.stop_code = "CRITICAL_PROCESS_DIED"

        self.stability = 100.0
        self.ambient_temp = max(26.0, 35.0 - perks.get("heatsink_base", 0) * 2.0)
        self.max_safe_temp = 100.0
        self.throttle_start_temp = 80.0

        # Memory + Fragmentation (Feature 8)
        self.ram_capacities = [8.0, 16.0, 24.0, 32.0, 64.0]
        self.ram_level = 1  # 16 GB
        self.fragmented_ram_gb = 0.0
        self.swap_bonus_gb = perks.get("ram_prealloc", 0) * 4.0

        # Power Supply Wattage Limit (Feature 9)
        self.psu_max_watts = 235.0
        self.psu_trip_timer = 0.0

        # Upgrades
        self.overclock_level = 0
        self.cooling_level = 0
        self.hyperthreading = False
        self.ai_sched_level = 0
        self.auto_defrag = False

        # Cooldowns
        self.fan_active = 0.0
        self.fan_cd = 0.0
        self.defrag_cd = 0.0
        self.av_cd = 0.0

        # Simulated Work Hour clock
        self.sim_hours = 8.55
        self.work_hour_active = False
        self.boss_event_timer = 32.0
        self.active_boss_banner = ""
        self.boss_banner_timer = 0.0

        self.cores = [CPUCore(i, temp=self.ambient_temp + 2.0 + i * 0.4) for i in range(4)]
        self.ready_queue: List[ProcessTask] = []
        self.selected_pid: Optional[int] = None
        self.next_pid = 1001
        self.next_chain_id = 1

        self.spawn_timer = 0.4
        self.ai_timer = 3.5
        self.shake_timer = 0.0
        self.alert_flash = 0.0

        # Sparkline histories (Feature 10)
        self.hist_cpu: List[float] = []
        self.hist_temp: List[float] = []
        self.hist_ram: List[float] = []
        self.hist_stab: List[float] = []
        self.hist_timer = 0.0

        # Filterable Event Log (Feature 20)
        self.logs: List[Tuple[str, str, Tuple[int, int, int]]] = []  # (level, formatted_msg, color)
        self.log_filter = "ALL"  # ALL | INFO | WARN | ERR

        self.popups.clear()
        self.particles.clear()
        self.dragging_proc = None

        self.log("INFO", f"Booted {APP_TITLE} v{APP_VERSION} [{self.difficulty_name}] ({diff['desc']})", self.C["accent"])
        self.log("INFO", f"Indexed {len(TOP_30_RECENT_APPS)} recent PC apps. Drag or press [1-4] to schedule.", self.C["good"])

        for _ in range(3):
            self.spawn_process(initial=True)
        self.spawn_chain_pair()
        if self.ready_queue:
            self.selected_pid = self.ready_queue[0].pid

    # --------------------------------------------------------------------------
    # COMPUTED METRICS
    # --------------------------------------------------------------------------
    @property
    def ram_total(self) -> float:
        return self.ram_capacities[self.ram_level] + self.swap_bonus_gb

    @property
    def ram_active_used(self) -> float:
        q = sum(p.ram_gb for p in self.ready_queue)
        c = sum(p.ram_gb for core in self.cores for p in core.tasks)
        return q + c

    @property
    def ram_total_occupied(self) -> float:
        return self.ram_active_used + self.fragmented_ram_gb

    @property
    def max_threads_per_core(self) -> int:
        return 2 if self.hyperthreading else 1

    @property
    def avg_package_temp(self) -> float:
        return sum(c.temp for c in self.cores) / 4.0

    @property
    def max_core_temp(self) -> float:
        return max(c.temp for c in self.cores)

    @property
    def total_cpu_load(self) -> float:
        slots = 4 * self.max_threads_per_core
        busy = sum(len(c.tasks) for c in self.cores)
        return min(100.0, (busy / slots) * 100.0)

    @property
    def current_watts(self) -> float:
        idle_w = 36.0 + self.overclock_level * 15.0
        core_w = sum(t.watts for c in self.cores for t in c.tasks)
        fan_w = 26.0 if self.fan_active > 0 else 5.0
        return idle_w + core_w + fan_w

    @property
    def sim_time_str(self) -> str:
        h = int(self.sim_hours) % 24
        m = int((self.sim_hours - int(self.sim_hours)) * 60)
        ampm = "AM" if h < 12 else "PM"
        dh = h if 1 <= h <= 12 else (12 if h % 12 == 0 else h % 12)
        return f"{dh:02d}:{m:02d} {ampm}"

    def log(self, level: str, msg: str, color: Tuple[int, int, int]) -> None:
        mins = int(self.uptime // 60)
        secs = self.uptime % 60
        stamp = f"[{mins:02d}:{secs:05.2f}] [{level}] {msg}"
        self.logs.append((level, stamp, color))
        if len(self.logs) > 40:
            self.logs.pop(0)

    def spawn_popup(self, x: float, y: float, text: str, color: Tuple[int, int, int]) -> None:
        self.popups.append(FloatingPopup(x, y, text, color))

    def spawn_particles(self, x: float, y: float, color: Tuple[int, int, int], count: int = 12) -> None:
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(35, 145)
            self.particles.append(
                Particle(x, y, math.cos(ang) * spd, math.sin(ang) * spd, color, random.uniform(2.5, 4.5))
            )

    def get_selected_process(self) -> Optional[ProcessTask]:
        if self.selected_pid is not None:
            for p in self.ready_queue:
                if p.pid == self.selected_pid:
                    return p
        if self.ready_queue:
            self.selected_pid = self.ready_queue[0].pid
            return self.ready_queue[0]
        return None

    def cycle_selection(self, step: int = 1) -> None:
        if not self.ready_queue:
            self.selected_pid = None
            return
        pids = [p.pid for p in self.ready_queue]
        if self.selected_pid not in pids:
            self.selected_pid = pids[0]
        else:
            idx = (pids.index(self.selected_pid) + step) % len(pids)
            self.selected_pid = pids[idx]
        self.audio.play("select")

    # --------------------------------------------------------------------------
    # PROCESS SPAWNING, CHAINS & BOSS EVENTS
    # --------------------------------------------------------------------------
    def spawn_process(
        self,
        initial: bool = False,
        force_kind: Optional[str] = None,
        chain_id: Optional[int] = None,
        chain_stage: int = 0,
        chain_boosted: bool = False,
    ) -> Optional[ProcessTask]:
        diff = DIFFICULTIES[self.difficulty_name]
        if force_kind:
            kind = force_kind
        elif initial:
            kind = random.choice(["SYSTEM", "USER", "BACKGROUND"])
        elif self.work_hour_active:
            kind = random.choices(["SYSTEM", "USER", "BACKGROUND", "MALWARE", "BOSS"], [0.24, 0.48, 0.14, 0.09, 0.05])[0]
        else:
            kind = random.choices(["SYSTEM", "USER", "BACKGROUND", "MALWARE", "BOSS"], [0.26, 0.42, 0.18, 0.10, 0.04])[0]

        spec = PROCESS_CATALOG[kind]
        is_recent = False
        if kind == "USER":
            name = random.choice(TOP_30_RECENT_APPS)
            is_recent = True
        elif kind == "BACKGROUND":
            name = random.choice(ALL_PC_APPS)
            is_recent = name in TOP_30_RECENT_APPS
        else:
            name = random.choice(spec["names"])

        scale = 1.0 + min(0.55, self.uptime / 360.0)
        work = round(random.uniform(*spec["work_range"]) * scale * (0.72 if chain_boosted else 1.0), 2)
        ram = round(random.uniform(*spec["ram_range"]), 2)
        deadline = round(random.uniform(*spec["deadline_range"]) * diff["deadline_mult"], 1)
        reward = int(spec["reward_base"] * diff["score_mult"] * (1.25 if chain_boosted else 1.0))

        # OOM check against RAM + Fragmented RAM
        if self.ram_total_occupied + ram > self.ram_total:
            self.stability = max(0.0, self.stability - 5.5)
            self.combo_streak = 0
            self.alert_flash = 0.45
            self.shake_timer = 0.25
            self.culprit_process = name
            self.audio.play("alert")
            self.log("ERR", f"OOM CRASH: {name} ({ram:.1f}GB) exceeded RAM (Frag: {self.fragmented_ram_gb:.1f}GB)!", self.C["bad"])
            self.spawn_popup(210, 140, "OOM OVERFLOW! -5.5% STAB", self.C["bad"])
            self.next_pid += 1
            if self.stability <= 0:
                self.trigger_bsod("PAGE_FAULT_IN_NONPAGED_AREA", f"Out of Memory launching {name} (Defrag RAM with [D]).")
            return None

        proc = ProcessTask(
            pid=self.next_pid,
            name=name,
            kind=kind,
            work_total=work,
            ram_gb=ram,
            heat_rate=spec["heat_rate"] * diff["heat_mult"],
            watts=spec["watts"],
            deadline_max=deadline,
            deadline_left=deadline,
            reward=reward,
            is_recent_pc=is_recent,
            chain_id=chain_id,
            chain_stage=chain_stage,
            chain_boosted=chain_boosted,
        )
        self.next_pid += 1
        self.ready_queue.append(proc)
        if self.selected_pid is None:
            self.selected_pid = proc.pid
        return proc

    def spawn_chain_pair(self) -> None:
        """Feature 5: Parent process that unlocks a fast bonus Child task upon completion."""
        cid = self.next_chain_id
        self.next_chain_id += 1
        parent = self.spawn_process(force_kind="SYSTEM", chain_id=cid, chain_stage=1)
        if parent:
            self.log("INFO", f"CHAIN #{cid}: Complete {parent.name} to unlock turbo child thread!", self.C["accent"])

    def trigger_boss_event(self) -> None:
        """Feature 14: Named Boss / Peak Workload Spike."""
        ev_name, kind, count, desc = random.choice(BOSS_EVENTS)
        self.active_boss_banner = f"EVENT: {ev_name} — {desc}"
        self.boss_banner_timer = 6.5
        self.audio.play("alert")
        self.shake_timer = 0.28
        self.log("WARN", f"WORKLOAD SPIKE: {ev_name} ({desc})", self.C["warn"])
        for _ in range(count):
            self.spawn_process(force_kind=kind)

    # --------------------------------------------------------------------------
    # SCHEDULING, DRAG-AND-DROP, PREEMPTION & DEFRAG
    # --------------------------------------------------------------------------
    def assign_to_core(self, core_idx: int, proc: Optional[ProcessTask] = None) -> bool:
        if not (0 <= core_idx < 4):
            return False
        target = proc or self.get_selected_process()
        if target is None:
            return False

        core = self.cores[core_idx]
        if len(core.tasks) >= self.max_threads_per_core:
            self.audio.play("alert")
            self.log("WARN", f"Core {core_idx} busy! Right-click slot to preempt or unlock Hyper-Threading.", self.C["warn"])
            self.spawn_popup(core.rect.centerx, core.rect.y + 18, "CORE BUSY!", self.C["warn"])
            return False

        if target in self.ready_queue:
            self.ready_queue.remove(target)
        target.assigned_core = core_idx
        core.tasks.append(target)
        self.audio.play("assign")
        self.spawn_particles(core.rect.centerx, core.rect.centery, target.color, 8)
        self.selected_pid = self.ready_queue[0].pid if self.ready_queue else None
        return True

    def preempt_task(self, core: CPUCore, task: ProcessTask) -> None:
        """Feature 4: Context-switch a running thread back into Ready Queue with small delay."""
        if task not in core.tasks:
            return
        core.tasks.remove(task)
        task.assigned_core = None
        task.context_switch_delay = 0.65
        self.ready_queue.insert(0, task)
        self.selected_pid = task.pid
        self.audio.play("preempt")
        self.spawn_popup(core.rect.centerx, core.rect.centery, "PREEMPTED (0.65s)", self.C["warn"])
        self.log("INFO", f"Context-switched {task.name} off Core {core.index} back to Ready Queue.", self.C["warn"])

    def kill_process(self, proc: ProcessTask, from_core: Optional[CPUCore] = None) -> None:
        px, py = (from_core.rect.centerx, from_core.rect.centery) if from_core else (220, 220)
        if from_core and proc in from_core.tasks:
            from_core.tasks.remove(proc)
        elif proc in self.ready_queue:
            self.ready_queue.remove(proc)
            if self.selected_pid == proc.pid:
                self.selected_pid = self.ready_queue[0].pid if self.ready_queue else None
        else:
            return

        self.killed_count += 1
        # Killing leaves small RAM fragmentation residue
        self.fragmented_ram_gb = min(self.ram_total * 0.45, self.fragmented_ram_gb + proc.ram_gb * 0.22)
        penalty = PROCESS_CATALOG[proc.kind]["kill_penalty"]
        self.audio.play("kill")
        self.spawn_particles(px, py, self.C["bad"], 14)

        if penalty > 0:
            self.stability = max(0.0, self.stability - penalty)
            self.combo_streak = 0
            self.alert_flash = 0.40
            self.shake_timer = 0.22
            self.culprit_process = proc.name
            self.spawn_popup(px, py - 12, f"KILLED! -{penalty:.0f}% STAB", self.C["bad"])
            self.log("ERR", f"SIGKILL on {proc.name} ({proc.badge}) damaged stability (-{penalty:.0f}%)!", self.C["bad"])
            if self.stability <= 0:
                self.trigger_bsod("IRQL_NOT_LESS_OR_EQUAL", f"Critical system process terminated: {proc.name}")
        else:
            bonus = 24 if proc.kind == "MALWARE" else 5
            self.cycles += bonus
            self.total_cycles_earned += bonus
            self.spawn_popup(px, py - 12, f"KILLED! +{bonus} CYC", self.C["good"])
            self.log("INFO", f"Terminated {proc.name} (+{bonus} CYC). Press [D] to defrag freed RAM.", self.C["good"])

    def trigger_fan_boost(self) -> None:
        if self.fan_cd <= 0.0 and self.fan_active <= 0.0:
            self.fan_active = 3.5
            self.fan_cd = 8.5
            self.audio.play("fan")
            self.spawn_popup(1120, 260, "FAN TURBO ENGAGED!", self.C["accent"])
            self.log("INFO", "Turbo Fan Overdrive active for 3.5s (+26W draw, rapid cooling).", self.C["accent"])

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

    def get_upgrade_cost(self, key: str) -> Optional[int]:
        if key == "overclock":
            return None if self.overclock_level >= 4 else 100 + self.overclock_level * 80
        if key == "cooling":
            return None if self.cooling_level >= 4 else 95 + self.cooling_level * 75
        if key == "ram":
            return None if self.ram_level >= len(self.ram_capacities) - 1 else 120 + self.ram_level * 105
        if key == "ht":
            return None if self.hyperthreading else 230
        if key == "ai":
            return None if self.ai_sched_level >= 3 else 145 + self.ai_sched_level * 110
        if key == "defrag_hw":
            return None if self.auto_defrag else 175
        return None

    def buy_upgrade(self, key: str) -> None:
        cost = self.get_upgrade_cost(key)
        if cost is None:
            return
        if self.cycles < cost:
            self.audio.play("alert")
            self.log("WARN", f"Insufficient Clock Cycles (need {cost} CYC).", self.C["warn"])
            return
        self.cycles -= cost
        self.audio.play("upgrade")

        if key == "overclock":
            self.overclock_level += 1
            self.psu_max_watts += 25.0
            self.log("INFO", f"Overclock Lv.{self.overclock_level}: +22% speed & +25W VRM PSU headroom.", self.C["warn"])
        elif key == "cooling":
            self.cooling_level += 1
            self.max_safe_temp = 100.0 + self.cooling_level * 4.0
            self.throttle_start_temp = 80.0 + self.cooling_level * 3.0
            self.log("INFO", f"Liquid Cooling Lv.{self.cooling_level}: Thermal limit raised to {self.max_safe_temp:.0f}°C.", self.C["accent"])
        elif key == "ram":
            self.ram_level += 1
            self.log("INFO", f"RAM Upgraded to {self.ram_total:.0f} GB capacity.", self.C["good"])
        elif key == "ht":
            self.hyperthreading = True
            self.log("INFO", "Hyper-Threading unlocked: 2 threads per core!", self.C["accent_alt"])
        elif key == "ai":
            self.ai_sched_level += 1
            self.log("INFO", f"AI Co-Scheduler Lv.{self.ai_sched_level} active.", self.C["accent"])
        elif key == "defrag_hw":
            self.auto_defrag = True
            self.log("INFO", "Hardware Auto-GC enabled: Continuously cleans RAM fragmentation!", self.C["good"])

    def trigger_bsod(self, code: str, reason: str) -> None:
        if self.screen_state == "BSOD":
            return
        self.screen_state = "BSOD"
        self.stop_code = code
        self.crash_reason = reason
        self.audio.sync_ambience(False)
        self.audio.play("bsod")

        # Save persistent meta stats (Feature 15)
        self.meta["best_uptime"] = max(float(self.meta.get("best_uptime", 0.0)), round(self.uptime, 2))
        self.meta["high_score"] = max(int(self.meta.get("high_score", 0)), self.total_cycles_earned)
        self.meta["total_processes"] = int(self.meta.get("total_processes", 0)) + self.completed_count
        self.meta["total_runs"] = int(self.meta.get("total_runs", 0)) + 1
        write_meta_save(self.meta)

    # --------------------------------------------------------------------------
    # MAIN SIMULATION STEP
    # --------------------------------------------------------------------------
    def update(self, dt: float) -> None:
        # Update popups & particles across states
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

        if self.screen_state != "PLAYING":
            self.audio.sync_ambience(False)
            return

        self.audio.sync_ambience(True)
        diff = DIFFICULTIES[self.difficulty_name]
        self.uptime += dt
        self.shake_timer = max(0.0, self.shake_timer - dt)
        self.alert_flash = max(0.0, self.alert_flash - dt)
        self.boss_banner_timer = max(0.0, self.boss_banner_timer - dt)

        # Work Hour simulated clock (09:00 - 17:00 rush)
        self.sim_hours = (self.sim_hours + dt * (4.0 / 60.0)) % 24.0
        cur_h = int(self.sim_hours) % 24
        in_wh = 9 <= cur_h < 17
        if in_wh and not self.work_hour_active:
            self.work_hour_active = True
            self.log("WARN", "WORK HOURS (09:00-17:00) STARTED! Multi-app surge incoming!", self.C["warn"])
            for _ in range(2):
                self.spawn_process(force_kind="USER")
        elif not in_wh and self.work_hour_active:
            self.work_hour_active = False
            self.cycles += 100
            self.total_cycles_earned += 100
            self.log("INFO", "Work hours ended (17:00)! +100 CYC overtime bonus.", self.C["good"])

        # Spawner & Boss Events
        base_interval = max(1.35, 3.0 - self.uptime / 140.0) * diff["spawn_mult"]
        if self.work_hour_active:
            base_interval *= 0.72
        self.spawn_timer -= dt
        if self.spawn_timer <= 0:
            self.spawn_timer = base_interval * random.uniform(0.85, 1.15)
            if random.random() < 0.14:
                self.spawn_chain_pair()
            else:
                self.spawn_process()

        self.boss_event_timer -= dt
        if self.boss_event_timer <= 0:
            self.boss_event_timer = random.uniform(36.0, 48.0)
            self.trigger_boss_event()

        # AI Scheduler
        if self.ai_sched_level > 0:
            self.ai_timer -= dt
            if self.ai_timer <= 0:
                self.ai_timer = max(1.8, 5.0 - self.ai_sched_level * 1.0)
                if self.ready_queue:
                    coolest = min(self.cores, key=lambda c: c.temp)
                    if len(coolest.tasks) < self.max_threads_per_core:
                        urgent = min(self.ready_queue, key=lambda p: p.deadline_left)
                        self.assign_to_core(coolest.index, urgent)

        # Cooldowns & Auto-Defrag
        self.fan_active = max(0.0, self.fan_active - dt)
        self.fan_cd = max(0.0, self.fan_cd - dt)
        self.defrag_cd = max(0.0, self.defrag_cd - dt)
        self.av_cd = max(0.0, self.av_cd - dt)
        if self.auto_defrag and self.fragmented_ram_gb > 0:
            self.fragmented_ram_gb = max(0.0, self.fragmented_ram_gb - 0.35 * dt)

        # PSU Wattage Limit Check (Feature 9)
        watts = self.current_watts
        if watts > self.psu_max_watts:
            self.psu_trip_timer += dt
            self.stability = max(0.0, self.stability - 2.2 * dt)
            self.shake_timer = max(self.shake_timer, 0.08)
            if self.psu_trip_timer >= 4.0 or self.stability <= 0:
                self.trigger_bsod(
                    "KERNEL_POWER_41_OVERCURRENT",
                    f"PSU circuit breaker tripped at {watts:.0f}W / {self.psu_max_watts:.0f}W max!",
                )
                return
        else:
            self.psu_trip_timer = max(0.0, self.psu_trip_timer - dt * 1.5)

        # Ready Queue updates
        for proc in list(self.ready_queue):
            if proc.context_switch_delay > 0:
                proc.context_switch_delay = max(0.0, proc.context_switch_delay - dt)
            proc.deadline_left -= dt
            if proc.kind == "MALWARE":
                proc.ram_gb = min(6.0, proc.ram_gb + 0.13 * dt)
                for c in self.cores:
                    c.temp += 0.38 * dt

            if proc.deadline_left <= 0:
                self.ready_queue.remove(proc)
                if self.selected_pid == proc.pid:
                    self.selected_pid = self.ready_queue[0].pid if self.ready_queue else None
                pen = PROCESS_CATALOG[proc.kind]["timeout_penalty"]
                self.stability = max(0.0, self.stability - pen)
                self.combo_streak = 0
                self.culprit_process = proc.name
                self.alert_flash = 0.45
                self.shake_timer = 0.25
                self.audio.play("alert")
                self.spawn_popup(210, 250, f"TIMEOUT! -{pen:.0f}% STAB", self.C["bad"])
                self.log("ERR", f"SLA TIMEOUT: {proc.name} expired (-{pen:.0f}% Stability)!", self.C["bad"])
                if self.stability <= 0:
                    self.trigger_bsod("DPC_WATCHDOG_VIOLATION", f"Critical SLA timeout on {proc.name}")
                    return

        # Per-Core Thermal Zones & Gradual Throttling Curves (Features 6 & 7)
        oc_mult = 1.0 + self.overclock_level * 0.22
        heat_mult = 1.0 + self.overclock_level * 0.25
        passive_cool = 4.9 + self.cooling_level * 2.1
        fan_cool = 18.0 if self.fan_active > 0 else 0.0

        for core in self.cores:
            if core.tasks:
                h_gen = sum(t.heat_rate for t in core.tasks) * heat_mult
                if len(core.tasks) == 2:
                    h_gen *= 0.86
                core.temp += (h_gen - (passive_cool * 0.45 + fan_cool)) * dt
            else:
                core.temp -= (passive_cool + fan_cool) * dt

            core.temp = max(self.ambient_temp, core.temp)
            self.peak_temp = max(self.peak_temp, core.temp)

            if core.temp >= self.max_safe_temp:
                self.culprit_process = core.tasks[0].name if core.tasks else f"Core {core.index}"
                self.trigger_bsod(
                    "WHEA_UNCORRECTABLE_THERMAL",
                    f"Core {core.index} reached {core.temp:.1f}°C (Shutdown limit {self.max_safe_temp:.0f}°C).",
                )
                return

            # Gradual thermal throttling curve from 80°C -> max_safe_temp
            if core.temp <= self.throttle_start_temp:
                throttle_ratio = 1.0
            else:
                span = max(1.0, self.max_safe_temp - self.throttle_start_temp)
                over = min(1.0, (core.temp - self.throttle_start_temp) / span)
                throttle_ratio = max(0.30, 1.0 - (over ** 1.25) * 0.70)

            core.throttle_pct = int((1.0 - throttle_ratio) * 100)
            ht_share = 0.72 if len(core.tasks) == 2 else 1.0
            eff_speed = oc_mult * throttle_ratio * ht_share
            core.clock_ghz = round(3.8 * eff_speed, 2)

            for task in list(core.tasks):
                if task.context_switch_delay > 0:
                    task.context_switch_delay = max(0.0, task.context_switch_delay - dt)
                    continue
                task.work_done += eff_speed * dt
                if task.work_done >= task.work_total:
                    core.tasks.remove(task)
                    self.completed_count += 1
                    self.combo_streak += 1
                    self.fragmented_ram_gb = min(self.ram_total * 0.45, self.fragmented_ram_gb + task.ram_gb * 0.14)
                    earned = task.reward + min(35, self.combo_streak * 2)
                    self.cycles += earned
                    self.total_cycles_earned += earned
                    if task.kind == "SYSTEM":
                        self.stability = min(100.0, self.stability + 2.5)

                    self.spawn_popup(core.rect.centerx, core.rect.y + 20, f"+{earned} CYC", self.C["good"])
                    self.spawn_particles(core.rect.centerx, core.rect.centery, self.C["good"], 12)

                    # Parent -> Child Chain unlock (Feature 5)
                    if task.chain_stage == 1 and task.chain_id is not None:
                        child = self.spawn_process(
                            force_kind="USER",
                            chain_id=task.chain_id,
                            chain_stage=2,
                            chain_boosted=True,
                        )
                        self.audio.play("chain")
                        if child:
                            self.log("INFO", f"CHAIN #{task.chain_id} UNLOCKED: {child.name} (+25% bonus)!", self.C["accent"])
                    else:
                        self.audio.play("complete")
                        self.log("INFO", f"Completed {task.name} on Core {core.index} (+{earned} CYC).", self.C["good"])

        # Sample Sparklines every 0.5s (last ~45 seconds)
        self.hist_timer += dt
        if self.hist_timer >= 0.5:
            self.hist_timer = 0.0
            self.hist_cpu.append(self.total_cpu_load / 100.0)
            self.hist_temp.append(min(1.0, (self.max_core_temp - self.ambient_temp) / max(1.0, self.max_safe_temp - self.ambient_temp)))
            self.hist_ram.append(min(1.0, self.ram_total_occupied / self.ram_total))
            self.hist_stab.append(self.stability / 100.0)
            for arr in (self.hist_cpu, self.hist_temp, self.hist_ram, self.hist_stab):
                if len(arr) > 90:
                    arr.pop(0)

        if self.max_core_temp >= self.throttle_start_temp or self.stability <= 25.0:
            self.shake_timer = max(self.shake_timer, 0.04)

    # --------------------------------------------------------------------------
    # RENDERING HELPERS & SCREENS
    # --------------------------------------------------------------------------
    def draw_panel(
        self,
        surf: pygame.Surface,
        rect: pygame.Rect,
        title: str,
        border_col: Optional[Tuple[int, int, int]] = None,
        right_tag: str = "",
    ) -> None:
        bcol = border_col or self.C["border"]
        pygame.draw.rect(surf, self.C["panel"], rect, border_radius=6)
        pygame.draw.rect(surf, bcol, rect, width=1, border_radius=6)
        hdr = pygame.Rect(rect.x + 1, rect.y + 1, rect.w - 2, 26)
        pygame.draw.rect(surf, self.C["panel_alt"], hdr, border_top_left_radius=5, border_top_right_radius=5)
        pygame.draw.line(surf, bcol, (rect.x, rect.y + 27), (rect.right, rect.y + 27), 1)
        surf.blit(self.font_md.render(title, True, self.C["accent"]), (rect.x + 10, rect.y + 5))
        if right_tag:
            rt = self.font_xs.render(right_tag, True, self.C["muted"])
            surf.blit(rt, (rect.right - rt.get_width() - 10, rect.y + 7))

    def draw_bar(
        self,
        surf: pygame.Surface,
        rect: pygame.Rect,
        ratio: float,
        col: Tuple[int, int, int],
        label: str = "",
    ) -> None:
        ratio = max(0.0, min(1.0, ratio))
        pygame.draw.rect(surf, self.C["bg"], rect, border_radius=4)
        if ratio > 0:
            pygame.draw.rect(surf, col, (rect.x, rect.y, max(4, int(rect.w * ratio)), rect.h), border_radius=4)
        pygame.draw.rect(surf, self.C["border"], rect, width=1, border_radius=4)
        if label:
            ls = self.font_xs.render(label, True, self.C["text"])
            surf.blit(ls, ls.get_rect(center=rect.center))

    def draw_sparkline(
        self,
        surf: pygame.Surface,
        rect: pygame.Rect,
        values: List[float],
        col: Tuple[int, int, int],
        label: str,
    ) -> None:
        pygame.draw.rect(surf, self.C["bg"], rect, border_radius=4)
        pygame.draw.rect(surf, self.C["border"], rect, width=1, border_radius=4)
        surf.blit(self.font_xs.render(label, True, self.C["muted"]), (rect.x + 6, rect.y + 3))
        if len(values) >= 2:
            step = (rect.w - 10) / max(1, len(values) - 1)
            pts = [
                (int(rect.x + 5 + i * step), int(rect.bottom - 4 - max(0.0, min(1.0, v)) * (rect.h - 20)))
                for i, v in enumerate(values)
            ]
            pygame.draw.lines(surf, col, False, pts, 2)

    def render(self) -> None:
        canvas = pygame.Surface((SCREEN_W, SCREEN_H))
        canvas.fill(self.C["bg"])
        self.ui_rects.clear()
        self.tooltip_lines.clear()
        mpos = self.window_to_canvas(pygame.mouse.get_pos())

        if self.screen_state == "BOOT":
            self.render_boot(canvas)
        elif self.screen_state == "TITLE":
            self.render_title(canvas, mpos)
        elif self.screen_state == "BSOD":
            self.render_bsod(canvas)
        else:
            self.render_gameplay(canvas, mpos)
            if self.screen_state == "PAUSED":
                self.render_pause_overlay(canvas, mpos)

        if self.updater.overlay_visible:
            self.render_updater_overlay(canvas, mpos)

        # Present scaled cleanly to actual window size
        win_w, win_h = self.screen.get_size()
        ox = random.randint(-4, 4) if (self.shake_timer > 0 and self.meta.get("shake", True)) else 0
        oy = random.randint(-4, 4) if (self.shake_timer > 0 and self.meta.get("shake", True)) else 0
        if (win_w, win_h) == (SCREEN_W, SCREEN_H):
            self.screen.blit(canvas, (ox, oy))
        else:
            scaled = pygame.transform.smoothscale(canvas, (win_w, win_h))
            self.screen.blit(scaled, (ox, oy))
        pygame.display.flip()

    def window_to_canvas(self, pos: Tuple[int, int]) -> Tuple[int, int]:
        win_w, win_h = self.screen.get_size()
        return int(pos[0] * (SCREEN_W / max(1, win_w))), int(pos[1] * (SCREEN_H / max(1, win_h)))

    def render_boot(self, surf: pygame.Surface) -> None:
        surf.blit(self.font_xl.render("AMERICAN MEGATRENDS // SILICON BIOS v3.0", True, self.C["accent"]), (80, 90))
        surf.blit(self.font_md.render("Performing Hardware Power-On Self-Test (POST)...", True, self.C["muted"]), (80, 132))
        y = 195
        for line in self.boot_steps[: self.boot_lines_shown]:
            surf.blit(self.font_lg.render(line, True, self.C["good"]), (80, y))
            y += 42
        surf.blit(self.font_sm.render("Press any key to skip POST...", True, self.C["dim"]), (80, SCREEN_H - 70))

    def render_title(self, surf: pygame.Surface, mpos: Tuple[int, int]) -> None:
        title = self.font_xl.render(f"{APP_TITLE}  [v{APP_VERSION}]", True, self.C["accent"])
        surf.blit(title, (70, 52))
        sub = self.font_md.render(
            "Real-Time CPU Kernel Scheduler, Thermal Management & Work-Hour Survival", True, self.C["muted"]
        )
        surf.blit(sub, (70, 92))

        # Left Card: Difficulty & Theme Selectors
        cfg_rect = pygame.Rect(70, 140, 580, 440)
        self.draw_panel(surf, cfg_rect, "SYSTEM CONFIGURATION")

        surf.blit(self.font_md.render("DIFFICULTY PRESET:", True, self.C["text"]), (92, 182))
        dy = 210
        for dname, dinfo in DIFFICULTIES.items():
            r = pygame.Rect(92, dy, 536, 44)
            self.ui_rects[f"diff:{dname}"] = r
            active = dname == self.difficulty_name
            pygame.draw.rect(surf, self.C["panel_alt"] if active else self.C["bg"], r, border_radius=5)
            pygame.draw.rect(surf, self.C["accent"] if active else self.C["border"], r, width=2 if active else 1, border_radius=5)
            surf.blit(self.font_md.render(f"{dname} ({dinfo['score_mult']:.2f}x Score)", True, self.C["accent"] if active else self.C["text"]), (r.x + 12, r.y + 6))
            surf.blit(self.font_xs.render(dinfo["desc"], True, self.C["muted"]), (r.x + 12, r.y + 24))
            dy += 52

        surf.blit(self.font_md.render("PHOSPHOR / UI THEME:", True, self.C["text"]), (92, 434))
        tx = 92
        for tname in THEMES:
            r = pygame.Rect(tx, 462, 128, 36)
            self.ui_rects[f"theme:{tname}"] = r
            active = tname == self.theme_name
            pygame.draw.rect(surf, self.C["panel_alt"] if active else self.C["bg"], r, border_radius=5)
            pygame.draw.rect(surf, self.C["accent"] if active else self.C["border"], r, width=2 if active else 1, border_radius=5)
            lbl = self.font_xs.render(tname, True, self.C["accent"] if active else self.C["text"])
            surf.blit(lbl, lbl.get_rect(center=r.center))
            tx += 136

        # Updater button on Title Screen
        upd_rect = pygame.Rect(92, 518, 536, 42)
        self.ui_rects["check_updates"] = upd_rect
        pygame.draw.rect(surf, self.C["panel_alt"], upd_rect, border_radius=5)
        pygame.draw.rect(surf, self.C["good"] if self.updater.state == "AVAILABLE" else self.C["accent_alt"], upd_rect, width=1, border_radius=5)
        u_lbl = self.font_md.render(f"CHECK FOR UPDATES  ({self.updater.message[:44]})", True, self.C["text"])
        surf.blit(u_lbl, u_lbl.get_rect(center=upd_rect.center))

        # Right Card: Meta Progression & Persistent Perks (Feature 15)
        meta_rect = pygame.Rect(680, 140, 570, 440)
        self.draw_panel(surf, meta_rect, "PERSISTENT BIOS PROFILE & RECORDS (save_data.json)")

        stats = [
            f"BEST SYSTEM UPTIME:     {self.meta.get('best_uptime', 0.0):.1f}s",
            f"HIGHEST CYCLE SCORE:    {self.meta.get('high_score', 0)} CYC",
            f"TOTAL TASKS COMPLETED:  {self.meta.get('total_processes', 0)}",
            f"HOST PC APPS INDEXED:   {len(TOP_30_RECENT_APPS)} Recent / {len(ALL_PC_APPS)} Total",
        ]
        sy = 185
        for st in stats:
            surf.blit(self.font_md.render(st, True, self.C["good"]), (705, sy))
            sy += 30

        surf.blit(self.font_md.render("PERMANENT HARDWARE PERKS (500 Total Score / Tier):", True, self.C["warn"]), (705, 325))
        perks = self.meta.get("perks", {})
        perk_defs = [
            ("starting_cycles", "Capacitor Bank", f"Lv.{perks.get('starting_cycles', 0)}/3 (+45 Start CYC)"),
            ("heatsink_base", "Copper Vapor Chamber", f"Lv.{perks.get('heatsink_base', 0)}/3 (-2°C Base Temp)"),
            ("ram_prealloc", "Optane Swap Cache", f"Lv.{perks.get('ram_prealloc', 0)}/3 (+4GB Swap)"),
        ]
        py = 360
        for pkey, pname, pdesc in perk_defs:
            pr = pygame.Rect(705, py, 520, 48)
            self.ui_rects[f"perk:{pkey}"] = pr
            lvl = perks.get(pkey, 0)
            req_score = (lvl + 1) * 500
            unlocked = self.meta.get("high_score", 0) >= req_score and lvl < 3
            pygame.draw.rect(surf, self.C["panel_alt"] if unlocked else self.C["bg"], pr, border_radius=5)
            pygame.draw.rect(surf, self.C["good"] if unlocked else self.C["border"], pr, width=1, border_radius=5)
            surf.blit(self.font_md.render(f"{pname} — {pdesc}", True, self.C["text"]), (pr.x + 12, pr.y + 7))
            tag = "MAXED" if lvl >= 3 else (f"CLICK TO UNLOCK (Req {req_score} High Score)" if unlocked else f"Locked (Need {req_score} High Score)")
            surf.blit(self.font_xs.render(tag, True, self.C["good"] if unlocked else self.C["muted"]), (pr.x + 12, pr.y + 27))
            py += 58

        # Big Start Button
        start_rect = pygame.Rect(70, 610, 1180, 64)
        self.ui_rects["start_game"] = start_rect
        pygame.draw.rect(surf, self.C["accent"], start_rect, border_radius=8)
        stxt = self.font_xl.render("INITIALIZE KERNEL & START SIMULATION  [ENTER]", True, self.C["bg"])
        surf.blit(stxt, stxt.get_rect(center=start_rect.center))

    def render_gameplay(self, surf: pygame.Surface, mpos: Tuple[int, int]) -> None:
        # Top Header Bar
        top_r = pygame.Rect(14, 8, SCREEN_W - 28, 46)
        pygame.draw.rect(surf, self.C["panel"], top_r, border_radius=6)
        pygame.draw.rect(surf, self.C["warn"] if self.work_hour_active else self.C["border"], top_r, width=2 if self.work_hour_active else 1, border_radius=6)

        surf.blit(self.font_lg.render(f"SILICON OVERLOAD v{APP_VERSION}", True, self.C["accent"]), (24, 20))
        wh_lbl = "WORK HOUR RUSH!" if self.work_hour_active else "NORMAL HOURS"
        surf.blit(self.font_md.render(f"CLOCK {self.sim_time_str} [{wh_lbl}]", True, self.C["warn"] if self.work_hour_active else self.C["muted"]), (315, 23))
        surf.blit(self.font_md.render(f"UPTIME {self.uptime:.1f}s | STREAK {self.combo_streak}x | CYCLES: {self.cycles}", True, self.C["good"]), (615, 23))

        if self.meta.get("show_fps", True):
            fps_s = self.font_xs.render(f"FPS:{int(self.clock.get_fps())}", True, self.C["muted"])
            surf.blit(fps_s, (SCREEN_W - 180, 25))

        pause_btn = pygame.Rect(SCREEN_W - 115, 15, 90, 32)
        self.ui_rects["pause_btn"] = pause_btn
        pygame.draw.rect(surf, self.C["panel_alt"], pause_btn, border_radius=4)
        pygame.draw.rect(surf, self.C["accent"], pause_btn, width=1, border_radius=4)
        pt = self.font_xs.render("PAUSE [ESC]", True, self.C["accent"])
        surf.blit(pt, pt.get_rect(center=pause_btn.center))

        # Boss Banner if active
        if self.boss_banner_timer > 0:
            br = pygame.Rect(425, 60, 540, 24)
            pygame.draw.rect(surf, self.C["bad"], br, border_radius=4)
            bt = self.font_xs.render(self.active_boss_banner, True, (255, 255, 255))
            surf.blit(bt, bt.get_rect(center=br.center))

        # LEFT PANEL: Ready Queue (Supports Drag-and-Drop + Hover Tooltip)
        q_panel = pygame.Rect(14, 62, 398, 566)
        self.draw_panel(surf, q_panel, f"READY QUEUE ({len(self.ready_queue)})", right_tag="Drag to Core or [1-4]")
        self.queue_card_rects.clear()
        cy = q_panel.y + 34
        for proc in self.ready_queue[:6]:
            crect = pygame.Rect(q_panel.x + 10, cy, q_panel.w - 20, 80)
            self.queue_card_rects.append((crect, proc))
            is_sel = proc.pid == self.selected_pid
            pygame.draw.rect(surf, self.C["panel_alt"] if is_sel else self.C["bg"], crect, border_radius=5)
            pygame.draw.rect(surf, self.C["accent"] if is_sel else proc.color, crect, width=2 if is_sel else 1, border_radius=5)

            badge_r = pygame.Rect(crect.x + 8, crect.y + 8, 34, 19)
            pygame.draw.rect(surf, proc.color, badge_r, border_radius=3)
            surf.blit(self.font_xs.render(proc.badge, True, self.C["bg"]), (badge_r.x + 6, badge_r.y + 3))

            chain_tag = f" [CHAIN #{proc.chain_id}]" if proc.chain_id else ""
            surf.blit(self.font_md.render(f"{proc.name[:20]}{chain_tag}", True, self.C["text"]), (crect.x + 48, crect.y + 8))
            surf.blit(self.font_xs.render(f"PID {proc.pid}", True, self.C["muted"]), (crect.right - 64, crect.y + 10))

            meta = f"Work:{proc.work_total:.1f}s | RAM:{proc.ram_gb:.1f}GB | +{proc.reward}CYC"
            surf.blit(self.font_xs.render(meta, True, self.C["muted"]), (crect.x + 10, crect.y + 33))

            urg = proc.urgency
            dcol = self.C["good"] if urg > 0.5 else (self.C["warn"] if urg > 0.25 else self.C["bad"])
            self.draw_bar(surf, pygame.Rect(crect.x + 10, crect.y + 55, crect.w - 20, 15), urg, dcol, f"DEADLINE: {proc.deadline_left:.1f}s")

            if crect.collidepoint(mpos):
                self.tooltip_lines = [
                    f"{proc.name} (PID {proc.pid}) [{proc.kind}]",
                    f"RAM Footprint: {proc.ram_gb:.2f} GB | Heat: +{proc.heat_rate:.1f}°C/s | Power: {proc.watts:.0f}W",
                    f"Kill Penalty: -{PROCESS_CATALOG[proc.kind]['kill_penalty']:.0f}% Stability | Timeout: -{PROCESS_CATALOG[proc.kind]['timeout_penalty']:.0f}%",
                ]
            cy += 87

        # CENTER TOP: 4 CPU Cores with Per-Core Thermal Zones & Throttling Curve
        c_panel = pygame.Rect(424, 62, 540, 366)
        self.draw_panel(
            surf,
            c_panel,
            "CPU CORES [1-4] (R-Click Slot to Preempt)",
            right_tag=f"Pkg Avg: {self.avg_package_temp:.1f}°C | HT: {'ON' if self.hyperthreading else 'OFF'}",
        )
        cw = (c_panel.w - 36) // 2
        ch = (c_panel.h - 56) // 2
        for i, core in enumerate(self.cores):
            crect = pygame.Rect(c_panel.x + 12 + (i % 2) * (cw + 12), c_panel.y + 34 + (i // 2) * (ch + 10), cw, ch)
            core.rect = crect
            is_drop_hover = self.dragging_proc is not None and crect.collidepoint(mpos)
            throttled = core.throttle_pct > 0
            bcol = self.C["good"] if is_drop_hover else (self.C["bad"] if throttled else (self.C["accent"] if core.tasks else self.C["border"]))
            pygame.draw.rect(surf, self.C["bg"], crect, border_radius=5)
            pygame.draw.rect(surf, bcol, crect, width=2 if (throttled or is_drop_hover) else 1, border_radius=5)

            thr_txt = f" [-{core.throttle_pct}% THR]" if throttled else ""
            surf.blit(self.font_md.render(f"CORE {i} {core.clock_ghz:.2f}GHz{thr_txt}", True, self.C["text"]), (crect.x + 10, crect.y + 7))
            tcol = self.C["bad"] if core.temp >= self.throttle_start_temp else (self.C["warn"] if core.temp > 65 else self.C["good"])
            ts = self.font_sm.render(f"{core.temp:.1f}°C", True, tcol)
            surf.blit(ts, (crect.right - ts.get_width() - 10, crect.y + 8))

            tratio = (core.temp - self.ambient_temp) / max(1.0, self.max_safe_temp - self.ambient_temp)
            self.draw_bar(surf, pygame.Rect(crect.x + 10, crect.y + 28, crect.w - 20, 7), tratio, tcol)

            slots = self.max_threads_per_core
            avail_h = crect.h - 46
            sh = avail_h if slots == 1 else (avail_h - 6) // 2
            for s_idx in range(slots):
                srect = pygame.Rect(crect.x + 10, crect.y + 40 + s_idx * (sh + 6), crect.w - 20, sh)
                if s_idx < len(core.tasks):
                    tk = core.tasks[s_idx]
                    pygame.draw.rect(surf, self.C["panel_alt"], srect, border_radius=4)
                    pygame.draw.rect(surf, tk.color, srect, width=1, border_radius=4)
                    cs_lbl = " [CTX-SW]" if tk.context_switch_delay > 0 else ""
                    surf.blit(self.font_sm.render(f"{tk.name[:19]}{cs_lbl}", True, self.C["text"]), (srect.x + 8, srect.y + 5))
                    p_lbl = self.font_xs.render(f"{int(tk.progress * 100)}%", True, tk.color)
                    surf.blit(p_lbl, (srect.right - p_lbl.get_width() - 8, srect.y + 7))
                    self.draw_bar(surf, pygame.Rect(srect.x + 8, srect.bottom - 16, srect.w - 16, 10), tk.progress, tk.color)
                else:
                    pygame.draw.rect(surf, self.C["panel"], srect, border_radius=4)
                    pygame.draw.rect(surf, self.C["border"], srect, width=1, border_radius=4)
                    el = self.font_xs.render(f"IDLE — Drop Here or Press [{i + 1}]", True, self.C["dim"])
                    surf.blit(el, el.get_rect(center=srect.center))

        # CENTER BOTTOM: Hardware Upgrades (F1-F6)
        u_panel = pygame.Rect(424, 436, 540, 192)
        self.draw_panel(surf, u_panel, "HARDWARE UPGRADES [F1-F6]", right_tag=f"PSU: {self.current_watts:.0f}/{self.psu_max_watts:.0f}W")
        self.upgrade_rects.clear()
        upgs = [
            ("overclock", "F1: OVERCLOCK", f"Lv.{self.overclock_level}/4 (+Speed/+PSU)", self.C["warn"]),
            ("cooling", "F2: LIQUID COOL", f"Lv.{self.cooling_level}/4 (Max {self.max_safe_temp:.0f}°C)", self.C["accent"]),
            ("ram", "F3: RAM EXPAND", f"{self.ram_total:.0f}GB Total Memory", self.C["good"]),
            ("ht", "F4: HYPER-THREAD", "2x Threads/Core" if self.hyperthreading else "Unlock 2 Slots/Core", self.C["accent_alt"]),
            ("ai", "F5: AI SCHEDULER", f"Lv.{self.ai_sched_level}/3 (Auto-Dispatch)", self.C["accent"]),
            ("defrag_hw", "F6: AUTO-GC CHIP", "Continuous RAM Defrag" if self.auto_defrag else "Auto-Clean Frag RAM", self.C["good"]),
        ]
        uw = (u_panel.w - 36) // 2
        for idx, (ukey, ulbl, usub, ucol) in enumerate(upgs):
            ur = pygame.Rect(u_panel.x + 12 + (idx % 2) * (uw + 12), u_panel.y + 34 + (idx // 2) * 50, uw, 43)
            self.upgrade_rects[ukey] = ur
            cost = self.get_upgrade_cost(ukey)
            ok = cost is not None and self.cycles >= cost
            pygame.draw.rect(surf, self.C["panel_alt"] if ok else self.C["bg"], ur, border_radius=5)
            pygame.draw.rect(surf, ucol if ok else self.C["border"], ur, width=1, border_radius=5)
            surf.blit(self.font_xs.render(ulbl, True, ucol if cost is not None else self.C["muted"]), (ur.x + 8, ur.y + 6))
            surf.blit(self.font_xs.render(usub, True, self.C["muted"]), (ur.x + 8, ur.y + 23))
            cs = self.font_sm.render("MAX" if cost is None else f"{cost}C", True, self.C["good"] if ok else self.C["dim"])
            surf.blit(cs, (ur.right - cs.get_width() - 8, ur.y + 13))

        # RIGHT PANEL: Telemetry Bars, 4 Sparkline Graphs & Active Controls
        t_panel = pygame.Rect(976, 62, 330, 566)
        self.draw_panel(surf, t_panel, "TELEMETRY & SPARKLINES")
        tx, tw, ty = t_panel.x + 12, t_panel.w - 24, t_panel.y + 34

        # Stability, RAM + Fragmentation, PSU Wattage
        scol = self.C["good"] if self.stability > 55 else (self.C["warn"] if self.stability > 25 else self.C["bad"])
        surf.blit(self.font_sm.render(f"STABILITY: {self.stability:.1f}%", True, scol), (tx, ty))
        self.draw_bar(surf, pygame.Rect(tx, ty + 18, tw, 15), self.stability / 100.0, scol)
        ty += 40

        ram_pct = self.ram_total_occupied / self.ram_total
        rcol = self.C["accent_alt"] if ram_pct < 0.85 else self.C["bad"]
        surf.blit(self.font_sm.render(f"RAM: {self.ram_active_used:.1f}G + {self.fragmented_ram_gb:.1f}G FRAG / {self.ram_total:.0f}G", True, rcol), (tx, ty))
        self.draw_bar(surf, pygame.Rect(tx, ty + 18, tw, 15), ram_pct, rcol, f"{int(ram_pct * 100)}%")
        ty += 40

        w_ratio = self.current_watts / self.psu_max_watts
        wcol = self.C["good"] if w_ratio < 0.85 else (self.C["warn"] if w_ratio <= 1.0 else self.C["bad"])
        surf.blit(self.font_sm.render(f"PSU POWER: {self.current_watts:.0f}W / {self.psu_max_watts:.0f}W", True, wcol), (tx, ty))
        self.draw_bar(surf, pygame.Rect(tx, ty + 18, tw, 15), w_ratio, wcol)
        ty += 44

        # 4 Interactive Mini-Graphs (Feature 10)
        gw = (tw - 8) // 2
        gh = 64
        self.draw_sparkline(surf, pygame.Rect(tx, ty, gw, gh), self.hist_cpu, self.C["accent"], f"CPU {self.total_cpu_load:.0f}%")
        self.draw_sparkline(surf, pygame.Rect(tx + gw + 8, ty, gw, gh), self.hist_temp, self.C["bad"], f"TEMP {self.max_core_temp:.0f}°C")
        ty += gh + 8
        self.draw_sparkline(surf, pygame.Rect(tx, ty, gw, gh), self.hist_ram, self.C["accent_alt"], f"RAM {int(ram_pct * 100)}%")
        self.draw_sparkline(surf, pygame.Rect(tx + gw + 8, ty, gw, gh), self.hist_stab, self.C["good"], f"STAB {self.stability:.0f}%")
        ty += gh + 12

        # Fan Boost & RAM Defrag Buttons
        self.action_rects.clear()
        fan_r = pygame.Rect(tx, ty, tw, 38)
        self.action_rects["fan"] = fan_r
        f_lbl = "FAN BOOST ACTIVE!" if self.fan_active > 0 else ("TURBO FAN BOOST [SPACE]" if self.fan_cd <= 0 else f"FAN COOLDOWN ({self.fan_cd:.1f}s)")
        pygame.draw.rect(surf, self.C["panel_alt"] if self.fan_cd <= 0 else self.C["bg"], fan_r, border_radius=5)
        pygame.draw.rect(surf, self.C["accent"] if self.fan_cd <= 0 else self.C["border"], fan_r, width=1, border_radius=5)
        fs = self.font_sm.render(f_lbl, True, self.C["accent"] if self.fan_cd <= 0 else self.C["muted"])
        surf.blit(fs, fs.get_rect(center=fan_r.center))
        ty += 46

        def_r = pygame.Rect(tx, ty, tw, 38)
        self.action_rects["defrag"] = def_r
        d_lbl = f"DEFRAG RAM [D] (-{self.fragmented_ram_gb:.1f}GB)" if self.defrag_cd <= 0 else f"DEFRAG COOLDOWN ({self.defrag_cd:.1f}s)"
        pygame.draw.rect(surf, self.C["panel_alt"] if self.defrag_cd <= 0 else self.C["bg"], def_r, border_radius=5)
        pygame.draw.rect(surf, self.C["good"] if self.defrag_cd <= 0 else self.C["border"], def_r, width=1, border_radius=5)
        ds = self.font_sm.render(d_lbl, True, self.C["good"] if self.defrag_cd <= 0 else self.C["muted"])
        surf.blit(ds, ds.get_rect(center=def_r.center))

        # BOTTOM PANEL: Filterable & Clearable System Event Log (Feature 20)
        l_panel = pygame.Rect(14, 636, SCREEN_W - 28, 152)
        self.draw_panel(surf, l_panel, "SYSTEM EVENT LOG", right_tag="[TAB/UP/DN] Select | [1-4] Run | [K] Kill | [D] Defrag")

        fx = l_panel.x + 210
        for flt in ("ALL", "INFO", "WARN", "ERR"):
            fr = pygame.Rect(fx, l_panel.y + 4, 52, 19)
            self.ui_rects[f"logflt:{flt}"] = fr
            act = self.log_filter == flt
            pygame.draw.rect(surf, self.C["accent"] if act else self.C["bg"], fr, border_radius=3)
            ft = self.font_xs.render(flt, True, self.C["bg"] if act else self.C["muted"])
            surf.blit(ft, ft.get_rect(center=fr.center))
            fx += 58

        clr_r = pygame.Rect(fx + 8, l_panel.y + 4, 58, 19)
        self.ui_rects["log_clear"] = clr_r
        pygame.draw.rect(surf, self.C["bad"], clr_r, border_radius=3)
        ct = self.font_xs.render("CLEAR", True, (255, 255, 255))
        surf.blit(ct, ct.get_rect(center=clr_r.center))

        filtered = [item for item in self.logs if self.log_filter == "ALL" or item[0] == self.log_filter]
        ly = l_panel.y + 33
        for _, msg, col in filtered[-5:]:
            surf.blit(self.font_xs.render(msg, True, col), (l_panel.x + 12, ly))
            ly += 21

        # Render Particles & Floating Popups (Feature 11)
        for pt in self.particles:
            pygame.draw.circle(surf, pt.color, (int(pt.x), int(pt.y)), int(pt.size))
        for pop in self.popups:
            ps = self.font_md.render(pop.text, True, pop.color)
            surf.blit(ps, ps.get_rect(center=(int(pop.x), int(pop.y))))

        # Render Dragging Ghost Card (Feature 3)
        if self.dragging_proc is not None:
            ghost = pygame.Rect(self.drag_pos[0] - 90, self.drag_pos[1] - 20, 180, 40)
            pygame.draw.rect(surf, self.C["panel_alt"], ghost, border_radius=5)
            pygame.draw.rect(surf, self.dragging_proc.color, ghost, width=2, border_radius=5)
            gt = self.font_sm.render(self.dragging_proc.name[:20], True, self.C["text"])
            surf.blit(gt, gt.get_rect(center=ghost.center))

        # Render Hover Tooltip (Feature 17)
        if self.tooltip_lines and self.dragging_proc is None and self.screen_state == "PLAYING":
            tw_box = max(self.font_xs.size(line)[0] for line in self.tooltip_lines) + 20
            th_box = len(self.tooltip_lines) * 18 + 12
            tx_box = min(SCREEN_W - tw_box - 12, mpos[0] + 14)
            ty_box = min(SCREEN_H - th_box - 12, mpos[1] + 14)
            tr = pygame.Rect(tx_box, ty_box, tw_box, th_box)
            pygame.draw.rect(surf, self.C["panel_alt"], tr, border_radius=5)
            pygame.draw.rect(surf, self.C["accent"], tr, width=1, border_radius=5)
            for idx_l, line in enumerate(self.tooltip_lines):
                surf.blit(self.font_xs.render(line, True, self.C["text"]), (tr.x + 10, tr.y + 6 + idx_l * 18))

    def render_pause_overlay(self, surf: pygame.Surface, mpos: Tuple[int, int]) -> None:
        ov = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        ov.fill((6, 10, 16, 200))
        surf.blit(ov, (0, 0))

        box = pygame.Rect(360, 130, 600, 520)
        self.draw_panel(surf, box, "SYSTEM PAUSED // SETTINGS & UPDATER", border_col=self.C["accent"])

        toggles = [
            ("tog:sfx", f"Synthesizer SFX: {'ENABLED' if self.audio.sfx_enabled else 'MUTED'}"),
            ("tog:ambience", f"Low-CPU Ambient Hum: {'ENABLED' if self.audio.ambience_enabled else 'OFF'}"),
            ("tog:shake", f"Thermal Screen Shake: {'ENABLED' if self.meta.get('shake', True) else 'OFF'}"),
            ("tog:fps", f"HUD FPS Counter: {'ENABLED' if self.meta.get('show_fps', True) else 'OFF'}"),
            ("tog:res", f"Window Resolution: {self.RESOLUTIONS[self.res_idx][0]}x{self.RESOLUTIONS[self.res_idx][1]}"),
            ("tog:theme", f"Color Theme: {self.theme_name}"),
            ("check_updates", f"Check for Updates (v{APP_VERSION})"),
            ("resume", "RESUME SIMULATION  [ESC / P]"),
            ("quit_title", "ABORT TO TITLE SCREEN"),
        ]
        by = box.y + 44
        for key, lbl in toggles:
            r = pygame.Rect(box.x + 40, by, box.w - 80, 40)
            self.ui_rects[key] = r
            col = self.C["good"] if key == "resume" else (self.C["bad"] if key == "quit_title" else self.C["accent"])
            pygame.draw.rect(surf, self.C["panel_alt"], r, border_radius=5)
            pygame.draw.rect(surf, col, r, width=1, border_radius=5)
            ts = self.font_md.render(lbl, True, col)
            surf.blit(ts, ts.get_rect(center=r.center))
            by += 49

    def render_updater_overlay(self, surf: pygame.Surface, mpos: Tuple[int, int]) -> None:
        ov = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        ov.fill((4, 8, 14, 215))
        surf.blit(ov, (0, 0))

        box = pygame.Rect(330, 220, 660, 310)
        self.draw_panel(surf, box, f"PYTHON AUTO-UPDATER // {self.updater.state}", border_col=self.C["accent"])

        surf.blit(self.font_md.render(self.updater.message, True, self.C["text"]), (box.x + 24, box.y + 52))
        if self.updater.release_notes:
            surf.blit(self.font_xs.render(f"Notes: {self.updater.release_notes[:78]}", True, self.C["muted"]), (box.x + 24, box.y + 82))

        self.draw_bar(surf, pygame.Rect(box.x + 24, box.y + 118, box.w - 48, 22), self.updater.progress, self.C["accent"], f"{int(self.updater.progress * 100)}%")

        if self.updater.state == "AVAILABLE":
            inst_r = pygame.Rect(box.x + 24, box.y + 170, 290, 46)
            self.ui_rects["upd_install"] = inst_r
            pygame.draw.rect(surf, self.C["good"], inst_r, border_radius=6)
            it = self.font_md.render("DOWNLOAD & VERIFY UPDATE", True, self.C["bg"])
            surf.blit(it, it.get_rect(center=inst_r.center))
        elif self.updater.state == "READY_RESTART":
            rst_r = pygame.Rect(box.x + 24, box.y + 170, 290, 46)
            self.ui_rects["upd_restart"] = rst_r
            pygame.draw.rect(surf, self.C["good"], rst_r, border_radius=6)
            rt = self.font_md.render("RESTART NOW (os.execv)", True, self.C["bg"])
            surf.blit(rt, rt.get_rect(center=rst_r.center))

        close_r = pygame.Rect(box.right - 220, box.y + 170, 196, 46)
        self.ui_rects["upd_close"] = close_r
        pygame.draw.rect(surf, self.C["panel_alt"], close_r, border_radius=6)
        pygame.draw.rect(surf, self.C["border"], close_r, width=1, border_radius=6)
        ct = self.font_md.render("CLOSE OVERLAY", True, self.C["text"])
        surf.blit(ct, ct.get_rect(center=close_r.center))

    def render_bsod(self, surf: pygame.Surface) -> None:
        surf.fill(BSOD_BLUE)
        surf.blit(self.font_xl.render(":(   KERNEL PANIC // SYSTEM HALTED", True, (255, 255, 255)), (90, 80))
        surf.blit(self.font_lg.render("Your processor encountered an unrecoverable scheduling fault.", True, (225, 238, 255)), (90, 132))
        surf.blit(self.font_md.render(f"STOP CODE:        {self.stop_code}", True, (255, 224, 120)), (90, 185))
        surf.blit(self.font_md.render(f"CULPRIT THREAD:   {self.culprit_process}", True, (255, 190, 190)), (90, 215))
        surf.blit(self.font_md.render(f"DIAGNOSTIC INFO:  {self.crash_reason}", True, (220, 238, 255)), (90, 245))

        rows = [
            f"UPTIME SURVIVED:      {self.uptime:.2f}s  (Best: {self.meta.get('best_uptime', 0.0):.2f}s)",
            f"PROCESSES HANDLED:    {self.completed_count}  (Terminated: {self.killed_count})",
            f"PEAK PACKAGE TEMP:    {self.peak_temp:.1f} °C",
            f"CLOCK CYCLES EARNED:  {self.total_cycles_earned}  (Record: {self.meta.get('high_score', 0)})",
        ]
        ry = 315
        for rline in rows:
            surf.blit(self.font_lg.render(rline, True, (255, 255, 255)), (110, ry))
            ry += 38

        rb = pygame.Rect(90, 520, 420, 56)
        self.ui_rects["bsod_reboot"] = rb
        pygame.draw.rect(surf, self.C["warn"], rb, border_radius=6)
        rt = self.font_lg.render("INSTANT COLD REBOOT  [R / ENTER]", True, self.C["bg"])
        surf.blit(rt, rt.get_rect(center=rb.center))

    # --------------------------------------------------------------------------
    # INPUT HANDLING (KEYBOARD FAST MODE + MOUSE DRAG-AND-DROP)
    # --------------------------------------------------------------------------
    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.VIDEORESIZE:
                self.screen = pygame.display.set_mode((max(960, event.w), max(600, event.h)), pygame.RESIZABLE)

            if event.type == pygame.KEYDOWN:
                if self.screen_state == "BOOT":
                    self.screen_state = "TITLE"
                    continue

                if self.updater.overlay_visible:
                    if event.key == pygame.K_ESCAPE:
                        self.updater.overlay_visible = False
                    continue

                if self.screen_state == "TITLE":
                    if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self.init_run_state()
                        self.screen_state = "PLAYING"
                    continue

                if self.screen_state == "BSOD":
                    if event.key in (pygame.K_r, pygame.K_RETURN, pygame.K_SPACE):
                        self.init_run_state()
                        self.screen_state = "PLAYING"
                    elif event.key == pygame.K_ESCAPE:
                        self.screen_state = "TITLE"
                    continue

                if event.key in (pygame.K_ESCAPE, pygame.K_p):
                    self.screen_state = "PAUSED" if self.screen_state == "PLAYING" else "PLAYING"
                    continue

                if self.screen_state == "PLAYING":
                    if event.key in (pygame.K_TAB, pygame.K_DOWN):
                        self.cycle_selection(1)
                    elif event.key == pygame.K_UP:
                        self.cycle_selection(-1)
                    elif event.key in (pygame.K_1, pygame.K_KP1):
                        self.assign_to_core(0)
                    elif event.key in (pygame.K_2, pygame.K_KP2):
                        self.assign_to_core(1)
                    elif event.key in (pygame.K_3, pygame.K_KP3):
                        self.assign_to_core(2)
                    elif event.key in (pygame.K_4, pygame.K_KP4):
                        self.assign_to_core(3)
                    elif event.key == pygame.K_k:
                        sel = self.get_selected_process()
                        if sel:
                            self.kill_process(sel)
                    elif event.key in (pygame.K_SPACE, pygame.K_f):
                        self.trigger_fan_boost()
                    elif event.key == pygame.K_d:
                        self.trigger_defrag()
                    elif event.key == pygame.K_F1:
                        self.buy_upgrade("overclock")
                    elif event.key == pygame.K_F2:
                        self.buy_upgrade("cooling")
                    elif event.key == pygame.K_F3:
                        self.buy_upgrade("ram")
                    elif event.key == pygame.K_F4:
                        self.buy_upgrade("ht")
                    elif event.key == pygame.K_F5:
                        self.buy_upgrade("ai")
                    elif event.key == pygame.K_F6:
                        self.buy_upgrade("defrag_hw")

            elif event.type == pygame.MOUSEMOTION:
                if self.dragging_proc is not None:
                    self.drag_pos = self.window_to_canvas(event.pos)

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if self.dragging_proc is not None:
                    drop_pos = self.window_to_canvas(event.pos)
                    for core in self.cores:
                        if core.rect.collidepoint(drop_pos):
                            self.assign_to_core(core.index, self.dragging_proc)
                            break
                    self.dragging_proc = None

            elif event.type == pygame.MOUSEBUTTONDOWN:
                pos = self.window_to_canvas(event.pos)
                if event.button == 1:
                    self._handle_left_click(pos)
                elif event.button == 3 and self.screen_state == "PLAYING":
                    self._handle_right_click(pos)

    def _handle_left_click(self, pos: Tuple[int, int]) -> None:
        if self.screen_state == "BOOT":
            self.screen_state = "TITLE"
            return

        # Updater overlay actions
        if self.updater.overlay_visible:
            if "upd_install" in self.ui_rects and self.ui_rects["upd_install"].collidepoint(pos):
                self.updater.start_install()
            elif "upd_restart" in self.ui_rects and self.ui_rects["upd_restart"].collidepoint(pos):
                self.updater.restart_application()
            elif "upd_close" in self.ui_rects and self.ui_rects["upd_close"].collidepoint(pos):
                self.updater.overlay_visible = False
            return

        # Shared named buttons
        for key, rect in self.ui_rects.items():
            if not rect.collidepoint(pos):
                continue
            if key == "start_game" or key == "bsod_reboot":
                self.init_run_state()
                self.screen_state = "PLAYING"
                return
            if key == "pause_btn":
                self.screen_state = "PAUSED"
                return
            if key == "resume":
                self.screen_state = "PLAYING"
                return
            if key == "quit_title":
                self.screen_state = "TITLE"
                return
            if key == "check_updates":
                self.updater.start_check(open_overlay=True)
                return
            if key.startswith("diff:"):
                self.difficulty_name = key.split(":", 1)[1]
                self.meta["difficulty"] = self.difficulty_name
                write_meta_save(self.meta)
                self.audio.play("select")
                return
            if key.startswith("theme:"):
                self.theme_name = key.split(":", 1)[1]
                self.meta["theme"] = self.theme_name
                write_meta_save(self.meta)
                self.audio.play("select")
                return
            if key.startswith("perk:"):
                pkey = key.split(":", 1)[1]
                perks = self.meta["perks"]
                lvl = perks.get(pkey, 0)
                if lvl < 3 and self.meta.get("high_score", 0) >= (lvl + 1) * 500:
                    perks[pkey] = lvl + 1
                    write_meta_save(self.meta)
                    self.audio.play("upgrade")
                return
            if key.startswith("logflt:"):
                self.log_filter = key.split(":", 1)[1]
                return
            if key == "log_clear":
                self.logs.clear()
                return
            if key == "tog:sfx":
                self.audio.sfx_enabled = not self.audio.sfx_enabled
                self.meta["sfx"] = self.audio.sfx_enabled
                write_meta_save(self.meta)
                return
            if key == "tog:ambience":
                self.audio.ambience_enabled = not self.audio.ambience_enabled
                self.meta["ambience"] = self.audio.ambience_enabled
                write_meta_save(self.meta)
                return
            if key == "tog:shake":
                self.meta["shake"] = not self.meta.get("shake", True)
                write_meta_save(self.meta)
                return
            if key == "tog:fps":
                self.meta["show_fps"] = not self.meta.get("show_fps", True)
                write_meta_save(self.meta)
                return
            if key == "tog:res":
                self.res_idx = (self.res_idx + 1) % len(self.RESOLUTIONS)
                self.meta["resolution_idx"] = self.res_idx
                write_meta_save(self.meta)
                self.screen = pygame.display.set_mode(self.RESOLUTIONS[self.res_idx], pygame.RESIZABLE)
                return
            if key == "tog:theme":
                names = list(THEMES.keys())
                self.theme_name = names[(names.index(self.theme_name) + 1) % len(names)]
                self.meta["theme"] = self.theme_name
                write_meta_save(self.meta)
                return

        if self.screen_state != "PLAYING":
            return

        # Queue selection + start drag-and-drop
        for crect, proc in self.queue_card_rects:
            if crect.collidepoint(pos):
                self.selected_pid = proc.pid
                self.dragging_proc = proc
                self.drag_pos = pos
                self.audio.play("select")
                return

        # Click core to assign selected process
        for core in self.cores:
            if core.rect.collidepoint(pos):
                self.assign_to_core(core.index)
                return

        # Upgrades & Telemetry actions
        for ukey, urect in self.upgrade_rects.items():
            if urect.collidepoint(pos):
                self.buy_upgrade(ukey)
                return
        if "fan" in self.action_rects and self.action_rects["fan"].collidepoint(pos):
            self.trigger_fan_boost()
        elif "defrag" in self.action_rects and self.action_rects["defrag"].collidepoint(pos):
            self.trigger_defrag()

    def _handle_right_click(self, pos: Tuple[int, int]) -> None:
        # Right-click core slot -> Preempt running process back to queue (Feature 4)
        for core in self.cores:
            if core.rect.collidepoint(pos) and core.tasks:
                slots = self.max_threads_per_core
                avail_h = core.rect.h - 46
                sh = avail_h if slots == 1 else (avail_h - 6) // 2
                for s_idx, task in enumerate(list(core.tasks)):
                    srect = pygame.Rect(core.rect.x + 10, core.rect.y + 40 + s_idx * (sh + 6), core.rect.w - 20, sh)
                    if srect.collidepoint(pos):
                        self.preempt_task(core, task)
                        return

        # Right-click queue card -> Kill process
        for crect, proc in self.queue_card_rects:
            if crect.collidepoint(pos):
                self.kill_process(proc)
                return

    def run(self) -> None:
        while True:
            dt = min(0.05, self.clock.tick(FPS) / 1000.0)
            self.handle_events()
            self.update(dt)
            self.render()


if __name__ == "__main__":
    SiliconOverloadApp().run()
