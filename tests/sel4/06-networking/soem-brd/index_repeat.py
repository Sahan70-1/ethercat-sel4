"""Exercise index rejection and a persistent responder in separate QEMU boots."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess as sp
import sys

from run import HERE, IMAGE, boot, ethercat_packets, require, setup_tap, stop, wait_for

CASES = ("wrong-index", "repeated")
REPEAT_IMAGE = HERE / "build-repeat/loader.img"
COUNT = 100
SLOTS = 16  # EC_MAXBUF in the tested SOEM configuration
DEADLINE = 2_000_000


def exercise(folder, image, responder):
    persistent = folder.name == "repeated"
    digest = hashlib.sha256(image.read_bytes()).hexdigest()
    (folder / "image.sha256").write_text(f"{digest}  {image.parent.name}/loader.img\n")
    path = folder / "responder.log"
    with path.open("xb") as stream:
        peer = sp.Popen([sys.executable, responder], stdout=stream, stderr=sp.STDOUT)
        try:
            wait_for(peer, path, b"listening on ecat-tap0", 4)
            boot(folder, image, watchdog=COUNT * 2.5 + 15 if persistent else 15)
            if persistent:
                require(peer.poll() is None, "Persistent responder exited during test")
            else:
                require(peer.wait(3) == 0, "Wrong-index responder failed")
        finally:
            stop(peer)
    verify(folder)


def check_frames(folder, count, wrong):
    frames = list(ethercat_packets(folder / "frames.pcap"))
    require(len(frames) == 2 * count, f"Expected {count} request/reply pairs, got {len(frames)} frames")
    mac = frames[0][6:12]
    require(mac != bytes(6) and not mac[0] & 1, "Invalid guest MAC")
    for n in range(1, count + 1):
        idx = n % SLOTS
        request, reply = frames[2*n-2:2*n]
        prefix = bytes.fromhex("88a4 0e10 07")
        fields = bytes.fromhex("0000 3001 0200 0000")
        tx = b"\xff"*6 + mac + prefix + bytes([idx]) + fields + bytes(34)
        rx = (mac + bytes.fromhex("02eca7000001") + prefix + bytes([2 if wrong else idx])
              + fields + bytes.fromhex("0200 0100") + bytes(30))
        require(request == tx, f"Bad BRD request {n}")
        require(reply == rx, f"Bad response {n}")


def verify(folder):
    wrong = folder.name == "wrong-index"
    count = 1 if wrong else COUNT
    log = (folder / "guest.log").read_text()
    require(log.count("SOEM: caller resumed, transaction complete") == 1, "Guest did not finish")
    calls = log.split("SOEM: ecx_BRD ")[1:]
    require(len(calls) == count, "Unexpected number of calls")
    passed = timed_out = failed = 0
    for n, call in enumerate(calls, 1):
        require(call.startswith(f"ADP=0 ADO=0x0130 bytes=2 timeout_us={DEADLINE}\n"),
                f"Bad parameters for request {n}")
        require(f"SOEM: seq={n} index={n % SLOTS}\n" in call, f"Bad sequence at {n}")
        results = re.findall(r"SOEM: returned wkc=(-?\d+) status=(0x[0-9a-f]+) elapsed_us=(\d+)", call)
        require(len(results) == 1, f"Missing or duplicate return at {n}")
        wkc, status, elapsed = (int(x, 0) for x in results[0])
        if (wkc, status) == (1, 2) and "SOEM: response validated" in call and elapsed < DEADLINE:
            passed += 1
        elif ((wkc, status) == (-1, 0xffff) and "SOEM: timeout EC_NOFRAME, data unchanged" in call
              and DEADLINE <= elapsed < DEADLINE + 500_000):
            timed_out += 1
        else:
            failed += 1
    summary = f"SOEM: passed={passed} timed_out={timed_out} failed={failed}"
    require(summary + "\nSOEM: caller resumed, transaction complete" in calls[-1], "Counts disagree")
    check_frames(folder, count, wrong)
    if wrong:
        marker = "SOEM: ignored wrong index expected=1 received=2"
        require(log.count(marker) == 1 and log.index(marker) < log.index("SOEM: returned")
                and timed_out == 1 and "SOEM: response validated" not in log,
                "Mismatched response was not explicitly discarded before timeout")
        print(f"wrong-index PASS: request=1 reply=2, ignored, wkc={wkc}, "
              f"status=0x{status:04x}, elapsed_us={elapsed}, caller resumed")
    else:
        sent = (folder / "responder.log").read_text().splitlines()
        expected = [f"sent seq={n} index={n % SLOTS} status=0x0002 wkc=1" for n in range(1, count+1)]
        require(sent == ["listening on ecat-tap0"] + expected, "Responder sequence mismatch")
        print(f"repeated: requests={count} replies={count} passed={passed} "
              f"timed_out={timed_out} failed={failed}")
        require(passed == count and "SOEM: ignored" not in log, "Repeated test had errors")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        for case in CASES:
            verify(args.output / case)
    else:
        require(IMAGE.is_file() and REPEAT_IMAGE.is_file(), "Run make all repeat first")
        setup_tap(args.output, CASES)
        exercise(args.output / "wrong-index", IMAGE, HERE.parent / "negative-tests/responder_bad_index.py")
        exercise(args.output / "repeated", REPEAT_IMAGE, HERE / "persistent.py")
