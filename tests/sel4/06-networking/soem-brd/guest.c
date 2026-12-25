#include <os/sddf.h>
#include <sddf/benchmark/config.h>
#include <sddf/serial/config.h>
#include <sddf/serial/queue.h>
#include <sddf/util/printf.h>
#include "soem/soem.h"
#include "libco.h"

__attribute__((section(".serial_client_config"))) serial_client_config_t serial_config;
__attribute__((section(".benchmark_client_config"))) benchmark_client_config_t benchmark_config;
static serial_queue_handle_t serial;
static ecx_portt port;

static _Alignas(16) unsigned char stack[16384];
static cothread_t events, worker;
static bool finished;

void brd_suspend(void)
{
    co_switch(events);
}

enum outcome { PASSED, TIMED_OUT, FAILED };

static enum outcome read_once(void)
{
    const int timeout_us = 2000000;
    uint16 status = 0xffff;
    sddf_printf("SOEM: ecx_BRD ADP=0 ADO=0x0130 bytes=2 timeout_us=%d\n", timeout_us);
    uint64_t start = brd_time_ns();
    int wkc = ecx_BRD(&port, 0, ECT_REG_ALSTAT, sizeof(status), &status, timeout_us);
    uint64_t elapsed = (brd_time_ns() - start) / 1000;
    status = etohs(status);
    sddf_printf("SOEM: returned wkc=%d status=0x%04x elapsed_us=%u\n",
                wkc, (unsigned)status, (unsigned)elapsed);
    if (port.state != EC_BUF_EMPTY) {
        sddf_printf("SOEM: FAIL buffer not released\n");
    } else if (wkc == 1 && status == 2) {
        sddf_printf("SOEM: response validated\n");
        return PASSED;
    } else if (wkc == EC_NOFRAME && elapsed >= (uint64_t)timeout_us && status == 0xffff) {
        sddf_printf("SOEM: timeout EC_NOFRAME, data unchanged\n");
        return TIMED_OUT;
    } else {
        sddf_printf("SOEM: FAIL unexpected result\n");
    }
    return FAILED;
}

static void read_status(void)
{
    unsigned counts[3] = {0};
    for (unsigned n = 1; n <= BRD_COUNT; ++n) {
        enum outcome result = read_once();
        counts[result]++;
        sddf_printf("SOEM: seq=%u index=%u\n", n, (unsigned)port.lastidx);
    }
    sddf_printf("SOEM: passed=%u timed_out=%u failed=%u\n",
                counts[PASSED], counts[TIMED_OUT], counts[FAILED]);
    sddf_printf("SOEM: caller resumed, transaction complete\n");
    finished = true;
    brd_suspend();
}

void init(void)
{
    serial_queue_init(&serial, serial_config.tx.queue.vaddr,
                      serial_config.tx.data.size, serial_config.tx.data.vaddr);
    serial_putchar_init(serial_config.tx.id, &serial);
    brd_port_init();
    events = co_active();
    worker = co_derive(stack, sizeof(stack), read_status);
    co_switch(worker);
}

void notified(sddf_channel ch)
{
    if (!finished && brd_wakeup_channel(ch)) {
        co_switch(worker);
    }
}
