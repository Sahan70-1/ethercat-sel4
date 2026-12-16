# meta.py installs raw_client.elf in client0. Replace only that ELF's inputs.
include $(RAW_CLIENT_DIR)/echo.mk

include $(SDDF)/libco/libco.mk
BRD_FLAGS = $(CFLAGS) -I$(SDDF)/libco -I.. -I$(SOEM)/include -I$(SOEM)/build/include -I$(SOEM)/osal
raw_client.elf: nicdrv.o ec_base.o libco.a
BRD_COUNT ?= 1
raw_client.o: ../guest.c ../guest.mk ../Makefile
	$(CC) $(BRD_FLAGS) -DBRD_COUNT=$(BRD_COUNT) -c $< -o $@
nicdrv.o: ../nicdrv.c
	$(CC) $(BRD_FLAGS) -c $< -o $@
ec_base.o: $(SOEM)/src/ec_base.c
	$(CC) $(BRD_FLAGS) -c $< -o $@

-include raw_client.d nicdrv.d ec_base.d
