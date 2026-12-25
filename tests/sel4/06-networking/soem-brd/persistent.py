"""Persistent simulated endpoint for the private QEMU TAP only."""
import socket

PEER = bytes.fromhex("02 ec a7 00 00 01")

with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x0003)) as tap:
    tap.bind(("ecat-tap0", 0))
    print("listening on ecat-tap0", flush=True)
    count = 0
    while True:
        frame = tap.recv(2048)
        if (len(frame) != 60 or frame[:6] != b"\xff" * 6 or
                frame[12:17] != bytes.fromhex("88a4 0e10 07") or
                frame[18:30] != bytes.fromhex("0000 3001 0200 0000 0000 0000")):
            continue
        reply = bytearray(frame)
        reply[:12] = frame[6:12] + PEER
        reply[26:30] = bytes.fromhex("0200 0100")
        tap.sendall(reply)
        count += 1
        print(f"sent seq={count} index={frame[17]} status=0x0002 wkc=1", flush=True)
