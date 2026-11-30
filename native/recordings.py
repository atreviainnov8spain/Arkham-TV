"""Local recording settings, programme schedule and MP4 output."""

from datetime import datetime
from hashlib import sha256
import json
import gettext
import os
from pathlib import Path
import platform
import re
import secrets
import shlex
import stat
import time
import unicodedata

from .channels import clean_channel_name


# Zero is the opt-in automatic recording quality on Linux. Older jobs keep their numeric resolution.
AUTO_QUALITY = 0
RECORDING_QUALITIES = {
    480: (854, 480, "3500k"),
    720: (1280, 720, "6500k"),
    1080: (1920, 1080, "12000k"),
    2160: (3840, 2160, "30000k"),
}


class RecordingError(Exception):
    pass


def default_recording_folder():
    if platform.system() != "Linux":
        return Path.home() / "Movies" / "Arkham TV"
    home = Path(os.environ.get("SNAP_REAL_HOME") or Path.home())

    def directory(value):
        value = value.replace("${HOME}", str(home)).replace("$HOME", str(home))
        if value.startswith("~/"):
            value = str(home / value[2:])
        path = Path(value)
        return path if path.is_absolute() and "\x00" not in value and "$" not in value else None

    if value := os.environ.get("XDG_VIDEOS_DIR"):
        if path := directory(value):
            return path / "Arkham TV"
    config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "user-dirs.dirs"
    try:
        for line in config.read_text(encoding="utf-8").splitlines():
            if re.match(r"^\s*XDG_VIDEOS_DIR\s*=", line):
                values = shlex.split(line.split("=", 1)[1], comments=True)
                if len(values) == 1 and (path := directory(values[0])):
                    return path / "Arkham TV"
    except (OSError, ValueError):
        pass
    # Confined packages may not be allowed to read the host's hidden config.
    for name in dict.fromkeys([gettext.dgettext("xdg-user-dirs", "Videos"), "Videos", "Vídeos"]):
        if (home / name).is_dir():
            return home / name / "Arkham TV"
    return home / "Videos" / "Arkham TV"


class Recordings:
    def __init__(self, data, default_folder):
        self.path = data / "grabaciones.json"
        self.thumbnails = data / "miniaturas"
        self.default_folder = default_folder
        self.folder = default_folder
        self.folder_is_default = True
        self.jobs = []
        try:
            stored = json.loads(self.path.read_text(encoding="utf-8"))
            folder, jobs = Path(stored["folder"]), stored["jobs"]
            if folder.is_absolute() and isinstance(jobs, list):
                source = stored.get("folderSource")
                home = Path(os.environ.get("SNAP_REAL_HOME") or Path.home())
                legacy = folder in {home / "Videos" / "Arkham TV", Path.home() / "Videos" / "Arkham TV"}
                try:
                    relative = folder.relative_to(home / "snap" / "arkham-tv")
                    legacy = legacy or (len(relative.parts) == 3 and
                        (relative.parts[0].isdigit() or relative.parts[0] in {"current", "common"}) and
                        relative.parts[1:] == ("Videos", "Arkham TV"))
                except ValueError:
                    pass
                self.folder_is_default = source == "default" or (source is None and platform.system() == "Linux" and legacy)
                # Change only the future default; saved jobs keep their own paths.
                self.folder = default_folder if self.folder_is_default else folder
                self.jobs = [job for job in jobs if isinstance(job, dict) and "state" in job]
        except (OSError, ValueError, KeyError, TypeError):
            pass
        for job in self.jobs:
            channel = job.get("channel")
            if isinstance(channel, dict) and isinstance(channel.get("name"), str):
                channel["name"] = clean_channel_name(channel["name"]) or channel["name"]
            if job["state"] in {"recording", "finishing"}:
                job.update(state="error", message="La aplicación se cerró durante la grabación.")

    def save(self, *, folder=None, jobs=None, folder_is_default=None):
        folder = self.folder if folder is None else folder
        jobs = self.jobs if jobs is None else jobs
        folder_is_default = self.folder_is_default if folder_is_default is None else folder_is_default
        pending = self.path.with_suffix(".tmp")
        try:
            pending.write_text(json.dumps({"folder": str(folder), "jobs": jobs,
                "folderSource": "default" if folder_is_default else "user"}, ensure_ascii=False), encoding="utf-8")
            pending.replace(self.path)
        finally:
            pending.unlink(missing_ok=True)
        self.folder, self.jobs = folder, jobs
        self.folder_is_default = folder_is_default

    def set_folder(self, value):
        try:
            path = Path(value).expanduser()
        except RuntimeError:
            raise RecordingError("Escribe la ruta completa de una carpeta local.") from None
        if not path.is_absolute():
            raise RecordingError("Escribe la ruta completa de una carpeta local.")
        path.mkdir(parents=True, exist_ok=True)
        self.save(folder=path.resolve(), folder_is_default=False)

    def schedule(self, channel, title, start, end, programme_start, *, manual=False, audio=None, quality=1080):
        now = int(time.time())
        if end <= max(now, start):
            raise RecordingError("Este programa ya ha terminado.")
        if any(job["state"] in {"scheduled", "recording", "finishing"} and job["start"] < end
               and max(now, start) < job["end"] for job in self.jobs):
            raise RecordingError("Ya hay una grabación que coincide con ese horario.")
        job = {"id": secrets.token_hex(8), "channel": {key: value for key, value in channel.items() if key != "audioTracks"}, "title": title, "start": start,
               "end": end, "programme_start": programme_start, "manual": manual,
               "state": "scheduled", "folder": str(self.folder), "audio": audio, "quality": quality}
        self.save(jobs=[*self.jobs, job])
        return job

    def update(self, job, **fields):
        updated = {**job, **fields}
        self.save(jobs=[updated if item is job else item for item in self.jobs])
        return updated

    def file_path(self, job):
        if not job.get("file"):
            return None
        path = Path(job["file"])
        if not path.is_absolute() or path.parent != Path(job.get("folder") or "") or path.suffix != ".mp4":
            raise RecordingError("La ruta de la grabación no es válida.")
        return path

    def playable_path(self, identifier):
        job = next((item for item in self.jobs if item["id"] == identifier and item["state"] in {"done", "error"}), None)
        path = self.file_path(job) if job else None
        if path is None:
            raise FileNotFoundError
        return path

    def open_video(self, identifier):
        path = self.playable_path(identifier)
        handle = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb")
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode):
            handle.close()
            raise FileNotFoundError
        return handle, info.st_size

    def thumbnail_source(self, identifier):
        path = self.playable_path(identifier)
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or not info.st_size:
            raise FileNotFoundError
        key = sha256(repr((path, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)).encode()).hexdigest()[:24]
        return path, self.thumbnails / f"{identifier}-{key}.jpg"

    def clear_thumbnails(self, identifier, *, keep=None):
        if re.fullmatch(r"[0-9a-f]{16}", identifier):
            for path in self.thumbnails.glob(f"{identifier}-*.jpg"):
                if path != keep:
                    try:
                        path.unlink(missing_ok=True)
                    except OSError:
                        pass

    def delete(self, identifier):
        job = next((item for item in self.jobs if item["id"] == identifier), None)
        if job is None or job["state"] not in {"done", "error", "cancelled"}:
            raise RecordingError("Esa grabación no se puede eliminar.")
        path = self.file_path(job)
        staged = None
        if path is not None:
            try:
                info = path.lstat()
            except FileNotFoundError:
                pass
            else:
                if not stat.S_ISREG(info.st_mode):
                    raise RecordingError("El archivo de la grabación no es válido.")
                staged = path.with_name(f".arkham-delete-{secrets.token_hex(16)}")
                path.rename(staged)
        try:
            self.save(jobs=[item for item in self.jobs if item is not job])
        except OSError:
            if staged is not None:
                staged.rename(path)
            raise
        if staged is not None:
            staged.unlink()
        self.clear_thumbnails(identifier)

    def reserve(self, job):
        folder = Path(job["folder"])
        folder.mkdir(parents=True, exist_ok=True)
        normalized = unicodedata.normalize("NFKD", job["title"])
        unaccented = "".join(character for character in normalized if not unicodedata.combining(character))
        title = re.sub(r"[^A-Za-z0-9]+", "_", unaccented).strip("_")[:145].rstrip("_") or "Grabacion"
        date = datetime.fromtimestamp(job["start"]).strftime("%Y_%m_%d_%H_%M")
        for number in range(1, 1000):
            suffix = f"_{number}" if number > 1 else ""
            path = folder / f"{title}_{date}{suffix}.mp4"
            try:
                with path.open("xb"):
                    return path
            except FileExistsError:
                continue
        raise RecordingError("No hay un nombre de archivo disponible para esta grabación.")
