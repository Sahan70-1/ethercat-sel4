#pragma once
#include <stdint.h>

/* Only declarations needed by the single-threaded base datagram API. */
#define OSAL_PACKED_BEGIN
#define OSAL_PACKED __attribute__((packed))
#define OSAL_PACKED_END
#define EC_PRINT(...) ((void)0)
typedef struct { int64_t tv_sec, tv_nsec; } ec_timet;
typedef struct osal_mutex osal_mutext;
