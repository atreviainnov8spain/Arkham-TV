"""Read-only Linux diagnostics. No media, transcript or credential contents."""
import json
import os
from pathlib import Path
import platform
from types import SimpleNamespace
from urllib.request import urlopen
from .local_ai import LocalAI, MODELS, DEFAULT_MODELS, TOOLS
from .recordings import Recordings, default_recording_folder

def report(root, data, hardware):
    root, data = Path(root), Path(data)
    ai = LocalAI(SimpleNamespace(data=data, recording=None, job=None), root / "bin")
    selected = DEFAULT_MODELS.copy()
    try:
        stored = json.loads(ai.model_settings.read_text(encoding="utf-8"))
        selected.update({family: kind for family, kind in stored.items()
            if isinstance(kind, str) and kind in MODELS and MODELS[kind]["family"] == family})
    except (OSError, ValueError, AttributeError):
        pass
    models = {family: {"id": kind, "name": MODELS[kind]["name"], "installed": ai._installed(kind)}
              for family, kind in selected.items()}
    recordings = Recordings(data, default_recording_folder())
    result = {"version": (root / "assets/version.txt").read_text().strip(),
        "machine": platform.machine(), "hardware": hardware,
        "recordingFolder": str(recordings.folder), "defaultRecordingFolder": str(recordings.default_folder),
        "models": models, "avx2": ai.simd,
        "engines": {name: str(ai._helper(name).name) if ai._helper(name).is_file() else None for name in TOOLS}}
    try:
        result["linuxBuild"] = (root / "assets/linux-build.txt").read_text().strip()
    except OSError:
        pass
    try:
        value = (data / "port").read_text().strip()
        if value.isdigit() and 0 < int(value) < 65536:
            with urlopen(f"http://127.0.0.1:{int(value)}/api/status", timeout=1) as response:
                state = json.loads(response.read(1024 * 1024))
            stream = state.get("stream")
            if isinstance(stream, dict):
                result["liveVideo"] = {"mode": stream.get("videoMode"),
                    "codec": stream.get("videoCodec"), "ready": bool(stream.get("ready")),
                    "fallback": stream.get("videoFallback")}
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    try:
        error = json.loads((ai.root / "diagnostico.json").read_text(encoding="utf-8"))
        result["lastEngineError"] = {key: error[key] for key in ("date", "engine", "stage", "errno", "timeout", "returncode") if key in error}
    except (OSError, ValueError, TypeError):
        pass
    return result
