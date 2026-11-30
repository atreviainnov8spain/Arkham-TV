# SPDX-License-Identifier: GPL-2.0-or-later
"""Hauppauge soloHD 2040:8268, EM28178 / Si2168 / Si2157 on macOS.
Board and chip protocols derived from Linux v6.12 em28xx and Silicon Labs drivers
by Antti Palosaari and the Linux media contributors.
"""
from contextlib import contextmanager
import ctypes as c
import hashlib
import os
from pathlib import Path
import time

from .af9035 import LIBRARY, USBError, build, check

DEVICE = "2040:8268"
MODEL = "Hauppauge WinTV-soloHD"
DEMOD = 0x64
TUNER = 0x60
FRAME_SIZE = 256 * 188


class SoloHD:
    def __init__(self):
        build()
        self.lib = c.CDLL(str(LIBRARY))
        ptr = c.c_void_p
        self.lib.solohd_open.argtypes = [c.POINTER(ptr)]
        self.lib.solohd_control.argtypes = [ptr, c.c_uint8, c.c_uint8, c.c_uint16, ptr, c.c_uint16]
        self.lib.solohd_prepare_pipe.argtypes = [ptr]
        self.lib.a835_close.argtypes = [ptr]
        self.lib.a835_reset_stream.argtypes = [ptr]
        self.lib.a835_read.argtypes = [ptr, c.c_int, ptr, c.POINTER(c.c_uint32), c.c_uint32]
        self.handle = ptr()
        check(self.lib.solohd_open(c.byref(self.handle)), "No se pudo abrir el Hauppauge soloHD")
        self.buffer = c.create_string_buffer(FRAME_SIZE)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.lib.a835_close(self.handle)

    def read(self, reg, size=1, request=0):
        buf = c.create_string_buffer(size)
        check(self.lib.solohd_control(self.handle, 0xc0, request, reg, buf, size), "Lectura del soloHD")
        return buf.raw

    def write(self, reg, data, request=0):
        check(self.lib.solohd_control(self.handle, 0x40, request, reg, data, len(data)), "Escritura del soloHD")

    def reg(self, addr, value):
        self.write(addr, bytes([value]))

    def i2c_status(self):
        deadline = time.monotonic() + .1
        while True:
            status = self.read(5)[0]
            if status == 0:
                return
            if status == 0x10 or time.monotonic() > deadline:
                raise USBError(f"El bus I²C del soloHD devolvió 0x{status:02x}.")
            time.sleep(.005)

    def cmd(self, address, payload, size=1):
        data = bytes.fromhex(payload) if isinstance(payload, str) else payload
        self.write(address << 1, data, 2)
        self.i2c_status()
        deadline = time.monotonic() + .15
        while size:
            response = self.read(address << 1, size, 2)
            self.i2c_status()
            if response[0] & 0x80:
                if response[0] & 0x40:
                    raise USBError(f"El chip 0x{address:02x} rechazó la orden 0x{data[0]:02x}.")
                return response
            if time.monotonic() > deadline:
                raise USBError(f"El chip 0x{address:02x} no respondió a tiempo.")
            time.sleep(.002)
        return b""

    @contextmanager
    def tuner_bus(self):
        self.cmd(DEMOD, "c0 0d 01", 0)
        try:
            yield
        finally:
            self.cmd(DEMOD, "c0 0d 00", 0)

    def boot(self):
        chip = self.read(0x0a)[0]
        if chip != 0x72:
            raise USBError(f"Puente inesperado en el soloHD: 0x{chip:02x}.")
        self.reg(0x0f, 0x07)  # 12 MHz bridge clock
        self.reg(6, 0x45)
        time.sleep(.05)
        self.reg(0x48, 0)
        self.reg(0x12, 0x37)
        time.sleep(.01)
        for reg, value, ms in [(0x80,255,0),(13,255,950),(0x80,0xbd,100),(0x80,0xfd,410),
                               (0x80,0x7d,300),(0x80,0x7c,60),(13,0x42,50),(0x5f,0x85,0)]:
            self.reg(reg, value)
            time.sleep(ms/1000)
        self.cmd(DEMOD, "c0 12 00 0c 00 0d 16 00 00 00 00 00 00", 0)
        self.cmd(DEMOD, "c0 06 01 0f 00 20 20 01")
        return self.cmd(DEMOD, "02", 13)

    def initialize(self):
        identity = self.boot()[1:5]
        firmware = firmware_for(identity)
        if len(firmware) % 17:
            raise USBError("Formato de firmware Si2168 incorrecto.")
        for offset in range(0, len(firmware), 17):
            size = firmware[offset]
            if not 1 <= size <= 16:
                raise USBError("Bloque de firmware Si2168 incorrecto.")
            self.cmd(DEMOD, firmware[offset+1:offset+1+size])
        self.cmd(DEMOD, "01 01")
        self.cmd(DEMOD, "11", 10)
        with self.tuner_bus():
            self.cmd(TUNER, "c0 00 0c 00 00 01 01 01 01 01 01 02 00 00 01")
            part = self.cmd(TUNER, "02", 13)
            if part[2] != 57 or part[12] != 0x50:
                raise USBError("Revisión del sintonizador Si2157 no compatible.")
            self.cmd(TUNER, "01 01")
            for prop in ("05", "06", "07"):
                self.cmd(TUNER, f"14 00 01 {prop} 01 00")
        self.reg(0x5f, self.read(0x5f)[0] & ~7)
        return identity

    def tune(self, frequency, system, bandwidth=8, symbol_rate=6900000):
        self.reg(0x5f, self.read(0x5f)[0] & ~7)
        self.lib.a835_reset_stream(self.handle)
        self.streaming = False
        modulation = {"DVB-T":0x20, "DVB-T2":0x70, "DVB-C":0x30}[system]
        with self.tuner_bus():
            mode = 0x30 if system == "DVB-C" else 0x20
            self.cmd(TUNER, bytes([0x14,0,3,7,mode | bandwidth,0]), 4)
            self.cmd(TUNER, "14 00 02 07 01 00", 4)
            self.cmd(TUNER, "14 00 06 07 88 13", 4)  # 5 MHz IF
            self.cmd(TUNER, b'\x41\x00\x00\x00' + frequency.to_bytes(4, "little"))
            time.sleep(.06)
        self.cmd(DEMOD, "88 02 02 02 02", 5)
        agc = {"DVB-T":"ff 98", "DVB-T2":"89 20", "DVB-C":"89 f0"}[system]
        self.cmd(DEMOD, "89 21 06 11 " + agc, 3)
        if system == "DVB-T2":
            self.cmd(DEMOD, "52 00 00")
        self.cmd(DEMOD, "51 03", 12)
        self.cmd(DEMOD, "12 08 04", 3)
        for prop in ("0c 10 12 00","06 10 24 00","07 10 00 24", f"0a 10 {modulation | bandwidth:02x} 01"):
            self.cmd(DEMOD, "14 00 " + prop, 4)
        if system == "DVB-C":
            self.cmd(DEMOD, bytes.fromhex("14 00 02 11") + (symbol_rate//1000).to_bytes(2,"little"), 4)
        for prop in ("0f 10 10 00","09 10 e3 18","08 10 d7 15","01 12 00 00","01 03 0c 00"):
            self.cmd(DEMOD, "14 00 " + prop, 4)
        self.cmd(DEMOD,"85")
        self.cmd(DEMOD,"14 00 01 10 16 00",4)  # parallel MPEG-TS
        self.system = system

    def signal(self):
        command, size = {"DVB-T":("a0 01",13),"DVB-T2":("50 01",14),"DVB-C":("90 01",9)}[self.system]
        reply = self.cmd(DEMOD, command, size)
        return reply[2] & 6 == 6, reply[3] / 4

    def acquire(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self.signal()[0]:
                return True
            time.sleep(.09)
        return False

    def transport(self):
        if not self.streaming:
            check(self.lib.solohd_prepare_pipe(self.handle), "Preparación del transporte USB")
            self.reg(0x5d, 0xff)
            self.reg(0x5f, (self.read(0x5f)[0] & ~7) | 1)
            self.streaming = True
        size = c.c_uint32(FRAME_SIZE)
        rc = self.lib.a835_read(self.handle, 1, self.buffer, c.byref(size), 600)
        if rc & 0xffffffff in (0xe00002d6, 0xe0004051):
            return b""
        check(rc, "Recepción USB del soloHD")
        return self.buffer.raw[:size.value]


# The demodulator loads its microcode into RAM after reset. Select by PART_INFO,
# never by the marketing name or by USB ID alone.
PATCHES = {
    b"DD60": ("d60", "5e1c860e95a8d92b2716b0075dd00e55f99c2c368e35340f6b527c366ff27ee7"),
    b"BD40": ("b40", "d25c7deb9f69dca232ce25ab108da8ff5013d6d39088e0ec3475d97ded8af718"),
}


def firmware_for(identity):
    import subprocess
    import tempfile
    if identity not in PATCHES:
        raise USBError(f"Demodulador soloHD no compatible: {identity.hex()}.")
    variant, digest = PATCHES[identity]
    name = f"dvb-demod-si2168-{variant}-01.fw"
    folder = Path(os.environ.get("ARKHAM_SOLOHD_FIRMWARE_DIR") or
                  Path.home() / "Library/Application Support/Arkham TV Desktop/firmware")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    if path.is_file():
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() == digest:
            return data
    revision = "90261ae2934329f6ca84dd6c72d10d0777bf4b0e"
    url = f"https://raw.githubusercontent.com/LibreELEC/dvb-firmware/{revision}/firmware/{name}"
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
        temporary = Path(tmp.name)
    try:
        subprocess.run(["/usr/bin/curl","--fail","--silent","--show-error","--location","--proto","=https",
                        "--proto-redir","=https","--max-time","30",url,"-o",str(temporary)],check=True)
        data = temporary.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise USBError(f"El firmware {name} no coincide con su SHA-256.")
        temporary.replace(path)
        return data
    finally:
        temporary.unlink(missing_ok=True)


def mux_spec(channel):
    """One argument per multiplex, including the settings saved by a cable scan."""
    return f"{channel['uhf']}:{channel['frequency']}:{channel.get('system', 'auto')}:{channel.get('symbolRate', 6900000)}"


def parse_mux(spec):
    from .af9035 import frequency_for
    uhf, freq, system, rate = spec.split(":")
    uhf, freq, rate = int(uhf), int(freq), int(rate)
    if system == "DVB-C":
        if uhf != 0 or not 42000000 <= freq <= 1002000000 or not 1000000 <= rate <= 7200000:
            raise ValueError("Frecuencia o tasa de símbolos de cable incorrecta.")
    elif system not in {"auto","DVB-T","DVB-T2"} or not 21 <= uhf <= 48 or freq != frequency_for(uhf):
        raise ValueError("Frecuencia de antena incorrecta.")
    return uhf, freq, system, rate


def receive(hw, mux, *, live=False):
    import sys
    uhf, freq, wanted, rate = mux
    print(f"UHF {uhf}", file=sys.stderr, flush=True)
    for system in (("DVB-T","DVB-T2") if wanted == "auto" else (wanted,)):
        hw.tune(freq, system, symbol_rate=rate)
        if not hw.acquire(6 if live else 4):
            continue
        # Lock alone does not imply usable transport, especially on weak RF.
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            first = hw.transport()
            if first:
                print("RF LOCKED", file=sys.stderr, flush=True)
                return system, first
    print("RF LOST", file=sys.stderr, flush=True)
    return None, b""


def run_action(hw, args):
    import json
    import sys
    from .af9035 import frequency_for, programs_from_transport
    from .audio_tracks import multiplex_metadata
    if args.action == "scan":
        if not 21 <= args.first <= args.last <= 48:
            raise ValueError("Rango UHF incorrecto.")
        muxes = [(n, frequency_for(n), "auto", 6900000) for n in range(args.first, args.last+1)]
    else:
        muxes = [parse_mux(spec) for spec in args.mux]
    services, programs, tracks = [], {}, {}
    for mux in muxes:
        uhf, freq, _, rate = mux
        system, first = receive(hw, mux, live=args.action == "stream")
        if args.action == "stream":
            if not first:
                raise USBError("El soloHD no ha recibido un múltiplex en esta frecuencia.")
            chunk = first
            last_data = next_signal = time.monotonic()
            while True:
                now = time.monotonic()
                if chunk:
                    sys.stdout.buffer.write(chunk)
                    sys.stdout.buffer.flush()
                    last_data = now
                elif now - last_data > 10:
                    raise USBError("Se interrumpió la recepción del soloHD.")
                if now >= next_signal:
                    lock, cnr = hw.signal()
                    print("RF LOCKED" if lock else "RF LOST", file=sys.stderr)
                    print(f"RF CNR {cnr:.1f}" if lock else "RF CNR UNAVAILABLE", file=sys.stderr,flush=True)
                    next_signal = now + 1
                chunk = hw.transport()
        if not first:
            continue
        data = bytearray(first)
        end = time.monotonic() + (8 if args.action == "guide" else 5)
        while time.monotonic() < end and len(data) < 48*1024*1024:
            data.extend(hw.transport())
        if args.action == "guide":
            events, audio = multiplex_metadata(data, freq)
            programs.update(events)
            tracks.update(audio)
        else:
            for channel in programs_from_transport(data, uhf, frequency=freq):
                channel["system"] = system
                if system == "DVB-C":
                    channel["symbolRate"] = rate
                services.append(channel)
            print(f"CHANNELS_FOUND {len(services)}", file=sys.stderr,flush=True)
    print(json.dumps({"programs": programs,"audioTracks": tracks} if args.action == "guide" else services,
                     ensure_ascii=False))


def main():
    import argparse
    import signal
    import subprocess
    import sys
    parser = argparse.ArgumentParser(description=MODEL)
    actions = parser.add_subparsers(dest="action", required=True)
    scan = actions.add_parser("scan")
    scan.add_argument("first", type=int)
    scan.add_argument("last", type=int)
    for name in ("stream","cable","guide"):
        actions.add_parser(name).add_argument("mux", nargs="+" if name=="guide" else 1)
    args = parser.parse_args()
    def stop(*_):
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, stop)
    try:
        with SoloHD() as hw:
            hw.initialize()
            run_action(hw, args)
    except BrokenPipeError:
        sys.stdout = None
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
