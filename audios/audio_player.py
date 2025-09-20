
from __future__ import annotations
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Type
import os
import subprocess
import platform

try:
    from mutagen import File as MutagenFile
    MUTAGEN_OK = True
except Exception:
    MUTAGEN_OK = False

AUDIO_DIR = Path(__file__).parent / "audios"
LOG_PATH = Path(__file__).parent / "audio_logs.json"


@dataclass
class AudioType:
    path: Path
    duration_sec: Optional[float] = field(default=None)

    def load_duration(self) -> None:

        if MUTAGEN_OK:
            try:
                m = MutagenFile(self.path)
                if m is not None and m.info is not None and getattr(m.info, "length", None):
                    self.duration_sec = float(m.info.length)
            except Exception:
                self.duration_sec = None

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def ext(self) -> str:
        return self.path.suffix.lower().lstrip(".")

class MP3Audio(AudioType):
    pass

class WAVAudio(AudioType):
    pass


class LogAudio:

    def __init__(self, path: Path) -> None:
        self.path = path
        self.data: Dict[str, Dict[str, int]] = {"files": {}}
        self._load()

    def _load(self) -> None:
        if self.path.exists():
            try:
                self.data = json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                self.data = {"files": {}}

    def _save(self) -> None:
        self.path.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")

    def _ensure_file(self, fname: str) -> None:
        self.data["files"].setdefault(fname, {"open_count": 0})

    def log_open(self, fname: str) -> None:
        self._ensure_file(fname)
        self.data["files"][fname]["open_count"] += 1
        self._save()

    def top_opened(self) -> Optional[tuple[str, Dict[str, int]]]:
        if not self.data["files"]:
            return None
        key = max(self.data["files"], key=lambda k: self.data["files"][k]["open_count"])
        return key, self.data["files"][key]


def open_with_system(file: Path) -> None:

    try:
        sysname = platform.system()
        if sysname == "Windows":
            os.startfile(str(file))
        elif sysname == "Darwin":
            subprocess.Popen(["open", str(file)])
        else:
            subprocess.Popen(["xdg-open", str(file)])
    except Exception as e:
        print("Sistem pleyerində açmaq alınmadı:", e)


EXT_CLASS_MAP: Dict[str, Type[AudioType]] = {
    "mp3": MP3Audio,
    "wav": WAVAudio,
}

def discover_audios(ext_filter: Optional[str] = None) -> List[AudioType]:
    AUDIO_DIR.mkdir(exist_ok=True)
    files = []
    for p in sorted(AUDIO_DIR.iterdir()):
        if not p.is_file():
            continue
        ext = p.suffix.lower().lstrip(".")
        if ext_filter and ext != ext_filter:
            continue
        if ext not in EXT_CLASS_MAP:
            continue
        cls = EXT_CLASS_MAP[ext]
        obj: AudioType = cls(p)
        obj.load_duration()
        files.append(obj)
    return files

def fmt_time(seconds: Optional[float]) -> str:
    if not seconds or seconds <= 0:
        return "0:00"
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"

def prompt_choice(prompt: str, choices: List[str]) -> int:

    while True:
        sel = input(prompt).strip()
        if not sel.isdigit():
            print(" Zəhmət olmasa nömrə daxil edin.")
            continue
        idx = int(sel) - 1
        if 0 <= idx < len(choices):
            return idx
        print("Uyğun olmayan seçim.")


def main() -> None:
    print("Music Player")

    logger = LogAudio(LOG_PATH)


    print("\nHansı formatı seçmək istəyirsən?")
    print("  [1] MP3")
    print("  [2] WAV")
    print("  [3] Hamısı")
    f_idx = prompt_choice("Seçim (1-3): ", ["mp3", "wav", "all"])
    ext_filter = None if f_idx == 2 else ["mp3", "wav"][f_idx]


    items = discover_audios(ext_filter)
    if not items:
        print("\n  audios qovluğunda uyğun fayl tapılmadı.")
        return

    print("\nTapılan fayllar:")
    for i, it in enumerate(items, 1):
        dur = fmt_time(it.duration_sec)
        print(f"  {i:2d}) {it.name}  [{it.ext.upper()}]  (uz.: {dur})")


    while True:
        print("\nMenyü:")
        print("  [1] Fayl seç və sistem pleyerində aç")
        print("  [2] Log xülasəsinə bax")
        choice = prompt_choice("Seçim (1-2): ", ["system_open", "exit"])

        if choice == 0:
            idx = prompt_choice("Sistem pleyerində hansını açmaq istəyirsən (nömrə): ", [it.name for it in items])
            selected = items[idx]
            logger.log_open(selected.name)
            open_with_system(selected.path)
            print("Sistem pleyerinə göndərildi.")

        else:

            print("\nInfo")
            top_o = logger.top_opened()
            if top_o:
                name, stats = top_o
                print(f"Ən çox açılan: {name}  — {int(stats['open_count'])} dəfə")
            else:
                print("Ən çox açılan: məlumat yoxdur")

            break

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nExit")
