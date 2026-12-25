#!/usr/bin/env python3
"""Run once in a fresh user/network namespace, or recheck saved evidence."""
import argparse
import hashlib
from pathlib import Path
import re
import struct
import subprocess as sp
import sys
import time

HERE = Path(__file__).resolve().parent
IMAGE = HERE / "build/loader.img"
RESPONDER = HERE.parent / "tap-response/ethercat_responder.py"
CASES = ("response", "timeout")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def wait_for(proc, path, marker, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if marker in path.read_bytes():
            return
        if proc.poll() is not None:
            break
        time.sleep(0.03)
    raise RuntimeError(f"Missing {marker!r} in {path}\n{path.read_text(errors='replace')[-900:]}")


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(3)
        except sp.TimeoutExpired:
            proc.kill()
            proc.wait()


def boot(folder, image=IMAGE, watchdog=15):
    args = [
        "qemu-system-aarch64", "-machine", "virt,virtualization=on", "-cpu", "cortex-a53",
        "-m", "2G", "-smp", "4", "-nographic", "-serial", "mon:stdio",
        "-device", f"loader,file={image},addr=0x70000000,cpu-num=0",
        "-global", "virtio-mmio.force-legacy=false",
        "-device", "virtio-net-device,netdev=netdev0,bus=virtio-mmio-bus.0",
        "-netdev", "tap,id=netdev0,ifname=ecat-tap0,script=no,downscript=no",
        "-object", "filter-dump,id=frames,netdev=netdev0,file=frames.pcap",
        "-d", "guest_errors",
    ]
    log = folder / "guest.log"
    with log.open("xb") as guest, (folder / "qemu.stderr").open("xb") as err:
        proc = sp.Popen(args, cwd=folder, stdin=sp.DEVNULL, stdout=guest, stderr=err)
        try:
            # Host watchdog failure is never a passing guest timeout.
            wait_for(proc, log, b"SOEM: caller resumed, transaction complete", watchdog)
            time.sleep(0.15)
        finally:
            stop(proc)


def setup_tap(out, cases):
    links = sp.check_output(["ip", "-br", "link"]).splitlines()
    require(len(links) == 1 and links[0].split()[0] == b"lo",
            "Use unshare -Urn in a fresh private network namespace")
    out.mkdir(parents=True, exist_ok=False)
    for case in cases:
        (out / case).mkdir()
    sp.run(["ip", "tuntap", "add", "dev", "ecat-tap0", "mode", "tap"], check=True)
    sp.run(["ip", "link", "set", "ecat-tap0", "up"], check=True)


def run(out):
    require(IMAGE.is_file(), "Build the guest first")
    setup_tap(out, CASES)
    digest = hashlib.sha256(IMAGE.read_bytes()).hexdigest()
    (out / "image.sha256").write_text(f"{digest}  loader.img\n")
    log = out / "response/responder.log"
    with log.open("xb") as stream:
        peer = sp.Popen([sys.executable, RESPONDER], stdout=stream, stderr=sp.STDOUT)
        try:
            wait_for(peer, log, b"listening on ecat-tap0", 4)
            boot(out / "response")
            require(peer.wait(3) == 0, "Responder failed")
        finally:
            stop(peer)
    verify(out / "response")
    # The one-shot responder has exited and been reaped before this boot.
    require(hashlib.sha256(IMAGE.read_bytes()).hexdigest() == digest, "Image changed")
    boot(out / "timeout")
    verify(out / "timeout")


def ethercat_packets(path):
    buf = path.read_bytes()
    require(len(buf) >= 24 and buf[:4] == bytes.fromhex("d4c3b2a1") and
            struct.unpack_from("<I", buf, 20)[0] == 1, "Expected QEMU Ethernet pcap")
    pos = 24
    while pos < len(buf):
        _, _, size, original = struct.unpack_from("<IIII", buf, pos)
        pos += 16
        require(14 <= size == original and pos + size <= len(buf), "Truncated packet")
        frame = buf[pos:pos+size]
        pos += size
        if frame[12:14] == bytes.fromhex("88a4"):
            yield frame


def verify(folder):
    reply = folder.name == "response"
    frames = list(ethercat_packets(folder / "frames.pcap"))
    require(len(frames) == (2 if reply else 1), "Wrong EtherCAT frame count")
    mac = frames[0][6:12]
    require(mac != bytes(6) and not mac[0] & 1, "Invalid guest MAC")
    header = bytes.fromhex("88a4 0e10 0701 0000 3001 0200 0000")
    require(frames[0] == b"\xff"*6 + mac + header + bytes(34), "Invalid BRD request")
    if reply:
        expected = mac + bytes.fromhex("02eca7000001") + header + bytes.fromhex("0200 0100")
        require(frames[1] == expected + bytes(30), "Unexpected response bytes")
    log = (folder / "guest.log").read_text()
    require("SOEM: FAIL" not in log and log.count("SOEM: ecx_BRD ") == 1, "Guest failure")
    deadlines = re.findall(r"SOEM: ecx_BRD ADP=0 ADO=0x0130 bytes=2 timeout_us=(\d+)", log)
    require(deadlines == ["2000000"], "Unexpected BRD parameters or guest deadline")
    deadline = int(deadlines[0])
    result = re.findall(r"SOEM: returned wkc=(-?\d+) status=(0x[0-9a-fA-F]+) elapsed_us=(\d+)", log)
    require(len(result) == 1, "Missing or duplicate SOEM return")
    wkc, status, elapsed = (int(x, 0) for x in result[0])
    if reply:
        require((wkc, status) == (1, 2) and elapsed < deadline, "Wrong SOEM WKC/status")
        marker = "SOEM: response validated"
    else:
        require((wkc, status) == (-1, 0xffff) and deadline <= elapsed < deadline + 500000,
                "Guest did not return EC_NOFRAME within the expected bound")
        marker = "SOEM: timeout EC_NOFRAME, data unchanged"
    require(marker in log and "SOEM: caller resumed, transaction complete" in log.split(marker)[1],
            "Missing post-call completion")
    print(f"{folder.name} PASS: one BRD, replies={len(frames)-1}, "
          f"wkc={wkc}, status=0x{status:04x}, elapsed_us={elapsed}, caller resumed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        for case in CASES:
            verify(args.output / case)
    else:
        run(args.output)
