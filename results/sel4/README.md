# seL4 experiment index

**Implementation and experiments** · [Prabash Rathnayaka (@prabashmalhara)](https://github.com/prabashmalhara) · Group 19, University of Peradeniya

The [test programs](../../tests/sel4/) run on ARM64 QEMU. Experiments 00–05 establish communication between Microkit protection domains and measure timing. Experiment 06 follows a frame from the VirtIO driver to a simulated responder and checks how the client handles unexpected replies.

| ID | Experiment | Evidence | Original commit |
| --- | --- | --- | --- |
| 00 | Microkit boot and serial output | [Results](00-microkit-hello-world) | [`1fbc80b`](https://github.com/Sahan70-1/ethercat-sel4/commit/1fbc80b4b931517656f6e6fa27eea70a86a658e1) |
| 01 | Bidirectional protection domain notifications | [Results](01-pd-communication) | [`7889a2c`](https://github.com/Sahan70-1/ethercat-sel4/commit/7889a2c48d5fa1ab8607ea836e7368760ba17683) |
| 02 | Shared memory transfers | [Results](02-shared-memory) | [`2103a92`](https://github.com/Sahan70-1/ethercat-sel4/commit/2103a92698d1fbc6c62c3273c17d3eb1186a6095) |
| 03 | Protected procedure call round-trip latency | [Results](03-ipc-latency) | [`ba31d19`](https://github.com/Sahan70-1/ethercat-sel4/commit/ba31d19cdcc6a8c26edf625e45ccd245f165aeea) |
| 04 | Notification-driven shared memory latency | [Results](04-notification-latency) | [`d363475`](https://github.com/Sahan70-1/ethercat-sel4/commit/d3634752681a4c891cfbd4c9d3be9a2827f8dfc7) |
| 05 | Periodic timer jitter across six runs | [Results](05-timer-jitter/six-run-analysis.txt) | [`485f2d8`](https://github.com/Sahan70-1/ethercat-sel4/commit/485f2d8c8485769b2606afb4a6ca8fe155e366c7) |
| 06A | TCP and UDP echo over sDDF VirtIO | [Results](06-networking/verification.txt) | [`bb4b0b3`](https://github.com/Sahan70-1/ethercat-sel4/commit/bb4b0b32393cfcdbe4070b3c9d427cee05cb3983) |
| 06B | Raw Ethernet transmission with EtherType `0x88A4` | [Results](06-networking/raw-ethernet/verification.txt) | [`63a99ed`](https://github.com/Sahan70-1/ethercat-sel4/commit/63a99eddb5b126b6ab9ce5ae1e254200b62ba547) |
| 06C | EtherCAT broadcast read of AL Status | [Results](06-networking/valid-datagram/verification.txt) | [`05f214f`](https://github.com/Sahan70-1/ethercat-sel4/commit/05f214f7564e2b8c7ee746542a6a475a039b5829) |
| 06D | Response validation with a simulated Linux endpoint | [Results](06-networking/tap-response/verification.txt) | [`cc3b004`](https://github.com/Sahan70-1/ethercat-sel4/commit/cc3b004cf83d1234119d2aa83eca90e5c8ac2efb) |
| 06E | Detection of incorrect working counter, index and AL Status | [Results](06-networking/negative-tests/verification.txt) | [`17ac065`](https://github.com/Sahan70-1/ethercat-sel4/commit/17ac065c937daf17e0919aef04312113d700f09c) |

## Interpreting the results

- **Timer jitter.** Experiment 05 sampled 10,000 callbacks in each of six runs with a requested period of 1 ms. Three runs used default QEMU timing and three used instruction-counted virtual time. Compare the two groups separately. Neither establishes a hardware timing guarantee.
- **Frame validation.** The raw frame in 06B checks transmission. The client in 06C constructs a protocol request. In 06D and 06E, a Linux responder supplies the working counter and AL Status. These tests cover selected response checks, leaving physical slave testing and full SOEM integration for separate experiments.
