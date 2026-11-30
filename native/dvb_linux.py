"""Tune DVB-T and DVB-T2 through the Linux DVB driver."""

import argparse
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys

from .af9035 import FIRMWARE_SHA256, frequency_for, programs_from_transport
from .devices import USB_MODELS
from . import solohd
from .audio_tracks import multiplex_metadata

FIRMWARE_BY_MODEL = {
    "A835": {"dvb-usb-af9035-02.fw": FIRMWARE_SHA256},
    # The driver selects the IT9135 firmware after reading the chip revision.
    "A835B": {
        "dvb-usb-it9135-01.fw": "2ce2f0da0054d64f14a5ec4a52f5e4ade2fcd9340f15df19516526eb3f6cae9a",
        "dvb-usb-it9135-02.fw": "65eb07f522b5f10f51bf70fa6ba758675b67da8982902a52b1331775a7159dec",
    },
}
HELPER = Path(__file__).resolve().parents[1] / "bin" / "arkham-dvb"


def usb_id(device):
    try:
        if os.environ.get("SNAP"):
            # The Snap base policy permits uevent reads on the DVB device's
            # ancestors. USB PRODUCT values omit leading zeroes.
            event = (device / "uevent").read_text()
            if "DEVTYPE=usb_device" not in event.splitlines():
                return None
            product = re.search(r"^PRODUCT=([0-9a-fA-F]{1,4})/([0-9a-fA-F]{1,4})/", event, re.MULTILINE)
            if not product:
                return None
            identifier = ":".join(f"{int(part, 16):04x}" for part in product.groups())
        else:
            identifier = ":".join((device / key).read_text().strip().lower() for key in ("idVendor", "idProduct"))
    except OSError:
        return None
    return identifier


def frontends():
    for entry in sorted(Path("/sys/class/dvb").glob("dvb*.frontend*")):
        match = re.fullmatch(r"dvb(\d+)\.frontend(\d+)", entry.name)
        if not match:
            continue
        device = entry.resolve()
        identifier = next((identifier for parent in device.parents
                           if (identifier := usb_id(parent))), None)
        adapter = Path("/dev/dvb") / f"adapter{match[1]}"
        paths = tuple(adapter / (name + match[2]) for name in ("frontend", "demux", "dvr"))
        # Some drivers expose several frontends with one shared demux/DVR pair.
        if match[2] != "0" and not any(path.exists() for path in paths[1:]):
            paths = (paths[0], adapter / "demux0", adapter / "dvr0")
        if all(path.exists() for path in paths):
            yield identifier, paths


def known_usb():
    if os.environ.get("SNAP"):
        return None
    seen = None
    for device in Path("/sys/bus/usb/devices").glob("*"):
        identifier = usb_id(device)
        if identifier == solohd.DEVICE:
            return identifier
        if seen is None and identifier in USB_MODELS:
            seen = identifier
    return seen


@lru_cache(maxsize=32)
def frontend_info(path, inode, changed_at):
    # Cache capability reads until the device node changes on unplug/replug.
    result = subprocess.run([str(HELPER), "--info", str(path)], capture_output=True,
                            text=True, errors="replace", timeout=2)
    if result.returncode == 2:
        return [], ""
    result.check_returncode()
    systems, _, name = result.stdout.partition("\n")
    return [system for system in systems.split() if system in {"DVB-T", "DVB-T2", "DVB-C"}], " ".join(name.split())


def select_tuner():
    fallback = None
    selected = None
    for identifier, paths in sorted(frontends(), key=lambda item: (item[0] != solohd.DEVICE, item[0] not in USB_MODELS)):
        solo = identifier == solohd.DEVICE
        model = USB_MODELS.get(identifier)
        if not all(os.access(path, mode) for path, mode in zip(paths, (os.R_OK | os.W_OK, os.R_OK | os.W_OK, os.R_OK))):
            fallback = fallback or ({"usb": identifier, "model": model, "connected": True, "ready": False,
                                     "message": "Tu usuario no tiene acceso al sintonizador DVB. Comprueba el grupo video y vuelve a iniciar sesión."}, ())
            continue
        try:
            stat = paths[0].stat()
            systems, name = frontend_info(paths[0], stat.st_ino, stat.st_ctime_ns)
        except (OSError, subprocess.SubprocessError):
            fallback = fallback or ({"usb": identifier, "model": model, "connected": True, "ready": False,
                                     "message": "No se pudo consultar el sintonizador DVB. Comprueba el controlador de Ubuntu."}, ())
            continue
        if not solo:
            systems = [system for system in systems if system != "DVB-C"]
        if systems:
            message = (f"{model} conectado al controlador DVB de Ubuntu" if model else
                       "Sintonizador conectado al controlador DVB de Ubuntu.")
            candidate = {"usb": identifier, "model": model, "name": name, "systems": systems,
                         "connected": True, "ready": True, "message": message}, paths
            if solo:
                candidate[0].update(name=solohd.MODEL, soloHD=True)
                return candidate
            if len(systems) == 2:
                return candidate
            selected = selected or candidate
            continue
        fallback = fallback or ({"usb": identifier, "model": model, "connected": True, "ready": False,
                                 "message": "El sintonizador no admite DVB-T ni DVB-T2."}, ())
    if selected:
        return selected
    if fallback:
        return fallback

    identifier = known_usb()
    if identifier == solohd.DEVICE:
        return {"usb": identifier, "name": solohd.MODEL, "connected": True, "ready": False,
                "message": "Ubuntu detecta el soloHD pero aún no ha creado su dispositivo DVB. Comprueba em28xx_dvb y el firmware Si2168."}, ()
    model = USB_MODELS.get(identifier)
    if not model:
        message = "Conecta un sintonizador DVB-T o DVB-T2. Si ya está conectado, comprueba que Ubuntu lo reconozca como dispositivo DVB."
    elif not all(firmware_present(name) for name in FIRMWARE_BY_MODEL[model]):
        message = f"El {model} necesita firmware. Ejecuta arkham-tv --preparar y reconecta el USB."
    else:
        message = f"Ubuntu aún no ha creado el dispositivo DVB. Reconecta el {model} y comprueba el módulo dvb_usb_af9035."
    return {"usb": identifier, "model": model, "connected": bool(identifier), "ready": False, "message": message}, ()


def firmware_present(name):
    directory = Path("/lib/firmware")
    release = os.uname().release
    return any((folder / (name + suffix)).is_file()
               for folder in (directory, directory / release, directory / "updates", directory / "updates" / release)
               for suffix in ("", ".xz", ".zst"))


def probe():
    if os.environ.get("SNAP") and subprocess.run(
        ["snapctl", "is-connected", "dvb"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    ).returncode:
        return {"usb": None, "connected": None, "ready": False,
                "message": "Activa el permiso de acceso DVB de Arkham TV en Ubuntu."}
    hardware, _ = select_tuner()
    if hardware["ready"] and not all(shutil.which(tool) for tool in ("ffmpeg", "ffprobe")):
        hardware.update(ready=False, message="Faltan las herramientas de reproducción. Abre el ejecutable de Arkham TV para Ubuntu.")
    return hardware


def main():
    parser = argparse.ArgumentParser(description="Sintonizador DVB de Arkham TV para Linux")
    parser.add_argument("action", choices=("scan", "stream", "guide", "cable"))
    parser.add_argument("channels", nargs="+")
    args = parser.parse_args()
    hardware, devices = select_tuner()
    if not devices:
        print(hardware["message"], file=sys.stderr)
        return 1
    command = [str(HELPER), *map(str, devices)]
    try:
        if args.action == "scan":
            first, last = map(int, args.channels)
            if not 21 <= first <= last <= 48:
                raise ValueError("Rango UHF incorrecto.")
            muxes = [(n, frequency_for(n), "auto", 0) for n in range(first, last + 1)]
        else:
            muxes = []
            for value in args.channels:
                if ":" in value:
                    mux = solohd.parse_mux(value)
                else:
                    uhf = int(value)
                    if not 21 <= uhf <= 48:
                        raise ValueError("Canal UHF incorrecto.")
                    mux = (uhf, frequency_for(uhf), "auto", 0)
                if mux[2] == "DVB-C" and not (hardware.get("soloHD") and "DVB-C" in hardware["systems"]):
                    raise ValueError("Conecta un soloHD con DVB-C para esta frecuencia.")
                muxes.append(mux)
            if args.action in ("cable", "stream") and len(muxes) != 1:
                raise ValueError("Especifica una sola frecuencia.")
            if args.action == "cable" and muxes[0][2] != "DVB-C":
                raise ValueError("Especifica una frecuencia de cable.")
    except ValueError as error:
        parser.error(str(error))

    def arguments(mux, seconds, system):
        uhf, frequency, _, rate = mux
        if hardware.get("soloHD"):
            return [*command, str(frequency), str(seconds), system, str(rate)]
        return [*command, str(uhf), str(seconds)]

    if args.action == "stream":
        mux = muxes[0]
        os.execv(HELPER, arguments(mux, 0, mux[2]))

    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    services, programs, audio = {}, {}, {}
    guide = args.action == "guide"
    try:
        for mux in muxes:
            uhf, frequency, system, rate = mux
            print(f"UHF {uhf}", file=sys.stderr, flush=True)
            # An initial RF lock can still yield no usable packets. Try T2
            # after T if no TV services were recovered on the soloHD.
            modes = ([m for m in hardware["systems"] if m in ("DVB-T", "DVB-T2")]
                     if hardware.get("soloHD") and system == "auto" else [system])
            for mode in modes:
                sample_seconds = 8 if guide else 3
                if not guide and hardware.get("soloHD"):
                    sample_seconds = 10 if mode == "DVB-T2" else 5
                capture = subprocess.run(arguments(mux, sample_seconds, mode), stdout=subprocess.PIPE, timeout=20)
                if capture.returncode == 2 or (not capture.returncode and not capture.stdout):
                    continue
                if capture.returncode:
                    return 1
                if guide:
                    events, tracks = multiplex_metadata(capture.stdout, frequency)
                    programs.update(events)
                    audio.update(tracks)
                else:
                    found = programs_from_transport(capture.stdout, uhf, frequency=frequency,
                                                    include_video_format=bool(hardware.get("soloHD")))
                    if not found:
                        continue
                    for service in found:
                        if hardware.get("soloHD"):
                            service["system"] = mode
                            if mode == "DVB-C":
                                service["symbolRate"] = rate
                        services[service["id"]] = service
                    print(f"CHANNELS_FOUND {len(services)}", file=sys.stderr, flush=True)
                break
    except KeyboardInterrupt:
        return 130
    except (OSError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 1
    result = ({"programs": programs, "audioTracks": audio} if guide else
              sorted(services.values(), key=lambda channel: channel["name"].casefold()))
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
