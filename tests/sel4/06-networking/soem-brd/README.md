# SOEM Broadcast Read in a seL4 protection domain

This WSL2/QEMU test suite reuses Experiment 06D's system description,
VirtIO-MMIO drivers and unmodified one-shot Python responder. The Makefile uses
the existing client0 ELF slot. It builds that client from guest.c, nicdrv.c,
sDDF libco and upstream SOEM src/ec_base.c. No Linux SOEM binaries run in the guest.

The guest calls `ecx_BRD(&port, 0, ECT_REG_ALSTAT, sizeof(status), &status, timeout_us)`
once per exchange. SOEM constructs the datagram and copies the returned data. The
port supplies the Ethernet header and sDDF queues, checks both MACs and the
echoed EtherCAT header, and reads the WKC from the received bytes. The port
supports one outstanding two-byte read. Indices begin at 1 and wrap modulo
EC_MAXBUF (16 for these builds). It has no retransmission,
discovery, redundant interface, PDO cycle or physical slave support.

While SOEM waits, the coroutine yields to Microkit. RX and timer notifications
resume it. A single guest timer bounds the wait, even with unrelated traffic.
The two-second deadline allows for variable emulation delays. During bring-up,
100 ms expired despite a valid reply in the QEMU capture. Guest elapsed times
include scheduling and emulation and cannot establish wire latency or real-time
performance.

## Reproduce from this directory

Use absolute paths. The tested versions were Microkit SDK 2.4.0, QEMU 8.2.2,
sDDF ae5086dff63f5a23785a26febe3d7fc8fe66c062, Acacia
ad9dad4d58b1491372d15325ed075ca9f5a85901 and SOEM 2.0.0 at
49fc34923b973c17700592319159af22157350c9. The build uses Clang/LLVM, make,
dtc and the same Acacia environment as 06D. SOEM needs its CMake-generated
build/include/soem/ec_options.h. For a new SOEM checkout, configure it with
`cmake -S "$SOEM" -B "$SOEM/build" -DSOEM_BUILD_SAMPLES=OFF` first.

```sh
base="$HOME/FYP/experiments/06D-20261216-H0Oax9"
. "$base/venv/bin/activate"
export SDDF="$base/external/sddf"
export MICROKIT_SDK="$HOME/tools/microkit-sdk-2.4.0"
export SOEM="$HOME/FYP/deps/SOEM"
make -j4
llvm-nm build/echo0.elf | grep -E 'ecx_BRD|ecx_setupdatagram|ecx_srconfirm'
out=$(mktemp -d)
unshare -Urn -- python3 run.py "$out/run"
python3 run.py --verify "$out/run"
```

The runner requires Linux user/network namespaces, iproute2 and /dev/net/tun.
It creates an unbridged TAP in an empty network namespace. Use a fresh output
directory name. The first boot has a responder. The runner waits for it to exit
and checks that the loader image is identical before the second boot. The host
watchdog fails the test if the guest does not log completion. The checker compares
the full EtherCAT frames including padding and rejects extra requests, missing
replies, incorrect status/WKC, early timeouts or missing post-call execution.
Other Ethernet traffic from the 06D environment is ignored.

## Review saved evidence

```sh
evidence=../../../../results/sel4/06-networking/soem-brd
python3 run.py --verify "$evidence"
(cd "$evidence" && sha256sum -c checksums.sha256)
```

## Wrong index and repeated BRDs

From the same directory with the environment above, run both builds and tests.

```sh
make -j4 all repeat
out=$(mktemp -d)
unshare -Urn -- python3 index_repeat.py "$out/run"
python3 index_repeat.py --verify "$out/run"
```

The first boot uses the single-request image and the existing 06E
responder_bad_index.py. Its only reply has index 2 in place of 1, with
AL Status 0x0002 and WKC 1. A passing test requires the guest transport to
log the rejection, wait for the original two-second deadline and return
EC_NOFRAME with the caller's 0xffff sentinel intact. The expected timeout
belongs to this negative test alone.

The second boot uses build-repeat/loader.img. A single persistent.py process
answers all 100 sequential reads and remains alive until QEMU stops. The
runner checks every request and reply byte, including the index across six
wraps, against the responder sequence and guest results. The guest counts
valid responses, timeouts and other failures separately. The host watchdog
only detects a hung guest. This is a functional test under emulation.

The original reply and timeout evidence stays in soem-brd. The two additional
cases have a separate directory and checksum manifest.

```sh
evidence=../../../../results/sel4/06-networking/soem-brd-index-repeat
python3 index_repeat.py --verify "$evidence"
(cd "$evidence" && sha256sum -c checksums.sha256)
```
