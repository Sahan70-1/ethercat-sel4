#pragma once
#include "soem/ec_type.h"

/* One outstanding BRD. Rotate SOEM slots so stale replies cannot satisfy
 * the immediately following request. Start at 1 for the 06D responder. */
_Static_assert(EC_MAXBUF >= 2 && EC_MAXBUF <= 256, "invalid SOEM slot count");
typedef struct {
    ec_bufT txbuf[EC_MAXBUF];
    ec_bufT rxbuf[EC_MAXBUF];
    int txbuflength[EC_MAXBUF];
    int state;
    uint8 lastidx;
} ecx_portt;
typedef struct ecx_redport ecx_redportt;

void brd_port_init(void);
void brd_suspend(void);
int brd_wakeup_channel(unsigned int ch);
uint64_t brd_time_ns(void);
uint8 ecx_getindex(ecx_portt *port);
void ecx_setbufstat(ecx_portt *port, uint8 idx, int state);
int ecx_srconfirm(ecx_portt *port, uint8 idx, int timeout);
