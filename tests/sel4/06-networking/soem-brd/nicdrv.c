#include <string.h>
#include <sddf/util/printf.h>
#include <os/sddf.h>
#include <sddf/network/config.h>
#include <sddf/network/constants.h>
#include <sddf/network/queue.h>
#include <sddf/timer/config.h>
#include <sddf/timer/client.h>
#include "nicdrv.h"

__attribute__((section(".net_client_config"))) net_client_config_t net;
__attribute__((section(".timer_client_config"))) timer_client_config_t timer_config;
static net_queue_handle_t tx, rx;

void brd_port_init(void)
{
    net_queue_init(&tx, net.tx.free_queue.vaddr, net.tx.active_queue.vaddr, net.tx.num_buffers);
    net_queue_init(&rx, net.rx.free_queue.vaddr, net.rx.active_queue.vaddr, net.rx.num_buffers);
    net_buffers_init(&tx, 0);
}

int brd_wakeup_channel(unsigned int ch)
{
    return ch == net.rx.id || ch == timer_config.driver_id;
}

uint64_t brd_time_ns(void)
{
    return sddf_timer_time_now(timer_config.driver_id);
}

uint8 ecx_getindex(ecx_portt *port)
{
    port->lastidx = (port->lastidx + 1) % EC_MAXBUF;
    uint8_t *frame = port->txbuf[port->lastidx];
    memset(frame, 0, sizeof(ec_bufT));
    memset(frame, 0xff, 6);
    memcpy(frame + 6, net.mac_addr.addr, 6);
    frame[12] = ETH_P_ECAT >> 8;
    frame[13] = ETH_P_ECAT & 0xff;
    port->state = EC_BUF_ALLOC;
    return port->lastidx;
}

void ecx_setbufstat(ecx_portt *port, uint8 idx, int state)
{
    if (idx == port->lastidx) {
        port->state = state;
    }
}

static bool in_region(region_resource_t region, net_buff_desc_t d, size_t len)
{
    return len <= NET_BUFFER_SIZE && len <= region.size && d.io_or_offset <= region.size - len;
}

static bool transmit(const uint8_t *frame, size_t len)
{
    net_buff_desc_t d;
    size_t padded = len < 60 ? 60 : len;
    if (net_queue_full_active(&tx) || net_dequeue_free(&tx, &d) != 0) {
        return false;
    }
    if (!in_region(net.tx_data, d, padded)) {
        return false;
    }
    uint8_t *dst = (uint8_t *)net.tx_data.vaddr + d.io_or_offset;
    memcpy(dst, frame, len);
    memset(dst + len, 0, padded - len);
    d.len = padded;
    d.oid = 0;
    if (net_enqueue_active(&tx, d) != 0) {
        return false;
    }
    sddf_notify(net.tx.id);
    return true;
}

static int receive(ecx_portt *port, uint8 idx, net_buff_desc_t d)
{
    static const uint8_t peer[] = {0x02, 0xec, 0xa7, 0, 0, 1};
    size_t len = port->txbuflength[idx];
    if (d.len < len || !in_region(net.rx_data, d, d.len)) {
        return EC_OTHERFRAME;
    }
    const uint8_t *frame = (uint8_t *)net.rx_data.vaddr + d.io_or_offset;
    /* Match the 06D endpoint and the entire SOEM-generated datagram header.
     * Payload and WKC must come from the wire, including unexpected values. */
    if (memcmp(frame, net.mac_addr.addr, 6) || memcmp(frame + 6, peer, 6) ||
        memcmp(frame + 12, port->txbuf[idx] + 12, 2)) {
        return EC_OTHERFRAME;
    }
    const ec_comt *datagram = (const ec_comt *)(frame + ETH_HEADERSIZE);
    if (datagram->index != idx) {
        sddf_printf("SOEM: ignored wrong index expected=%u received=%u\n",
                    (unsigned)idx, (unsigned)datagram->index);
        return EC_OTHERFRAME;
    }
    if (memcmp(datagram, port->txbuf[idx] + ETH_HEADERSIZE, EC_HEADERSIZE)) {
        return EC_OTHERFRAME;
    }
    memcpy(port->rxbuf[idx], frame + ETH_HEADERSIZE, len - ETH_HEADERSIZE);
    return frame[len - 2] | ((int)frame[len - 1] << 8);
}

int ecx_srconfirm(ecx_portt *port, uint8 idx, int timeout)
{
    uint64_t start = brd_time_ns();
    if (idx != port->lastidx || timeout <= 0 || port->state != EC_BUF_ALLOC ||
        port->txbuflength[idx] != ETH_HEADERSIZE + EC_HEADERSIZE + 2 + EC_WKCSIZE ||
        !transmit(port->txbuf[idx], port->txbuflength[idx])) {
        return EC_ERROR;
    }
    port->state = EC_BUF_TX;
    /* Keep SOEM's synchronous stack, but let Microkit dispatch RX or timer
     * notifications. Unrelated packets never restart the deadline. */
    uint64_t limit = (uint64_t)timeout * 1000;
    uint64_t elapsed = brd_time_ns() - start;
    if (elapsed >= limit) {
        return EC_NOFRAME;
    }
    sddf_timer_set_timeout(timer_config.driver_id, limit - elapsed);
    while (brd_time_ns() - start < limit) {
        net_buff_desc_t d;
        if (net_dequeue_active(&rx, &d) != 0) {
            net_request_signal_active(&rx);
            if (net_queue_empty_active(&rx)) {
                brd_suspend();
            }
            net_cancel_signal_active(&rx);
            continue;
        }
        int wkc = receive(port, idx, d);
        if (net_enqueue_free(&rx, d) != 0) {
            return EC_ERROR;
        }
        if (net_require_signal_free(&rx)) {
            net_cancel_signal_free(&rx);
            sddf_notify(net.rx.id);
        }
        if (wkc >= 0) {
            port->state = EC_BUF_COMPLETE;
            return wkc;
        }
    }
    return EC_NOFRAME;
}
