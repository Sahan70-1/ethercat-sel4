#include <microkit.h>

void init(void)
{
    microkit_dbg_puts("\n[PI4-8GB] seL4 Microkit 2.4.0 DEBUG | startup OK | boot PD running\n");
}

void notified(microkit_channel channel)
{
    (void)channel;
}
