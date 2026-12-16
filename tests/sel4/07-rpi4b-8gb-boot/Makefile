MICROKIT_SDK ?= $(HOME)/tools/microkit-sdk-2.4.0
BOARD := rpi4b_8gb
CONFIG := debug
BSP := $(MICROKIT_SDK)/board/$(BOARD)/$(CONFIG)
CC := clang
LD := ld.lld
FLAGS := --target=aarch64-none-elf -mcpu=cortex-a72 -mstrict-align -ffreestanding \
         -nostdlib -O2 -g -Wall -Werror -Wno-unused-function -I$(BSP)/include

.PHONY: all check
all: build/boot/loader.img build/boot/config.txt

check:
	@test "$$(cat $(MICROKIT_SDK)/VERSION)" = 2.4.0
	@test -f $(BSP)/elf/loader.elf
	@grep -Eq '^#define CONFIG_PRINTING +1' $(BSP)/include/kernel/gen_config.h

build/boot:
	mkdir -p $@

build/boot.o: boot.c Makefile | check build/boot
	$(CC) $(FLAGS) -c $< -o $@

build/boot.elf: build/boot.o $(BSP)/lib/libmicrokit.a $(BSP)/lib/microkit.ld
	$(LD) -L$(BSP)/lib $< -lmicrokit -Tmicrokit.ld -o $@

build/boot/loader.img build/report.txt &: build/boot.elf boot.system $(BSP)/elf/loader.elf | check
	$(MICROKIT_SDK)/bin/microkit boot.system --search-path build \
	    --board $(BOARD) --config $(CONFIG) --image-type binary \
	    -o build/boot/loader.img -r build/report.txt

build/boot/config.txt: config.txt | build/boot
	cp $< $@
