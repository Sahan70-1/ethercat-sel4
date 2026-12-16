# Reuse the 06D system description and drivers in a private build directory.
export BUILD_DIR := $(CURDIR)/build
export RAW_CLIENT_DIR := $(abspath ../tap-response)
export SMP_CONFIG := $(RAW_CLIENT_DIR)/core_config/single_core.json
export ECHO_INCLUDE := $(RAW_CLIENT_DIR)/include
export MICROKIT_BOARD := qemu_virt_aarch64
export MICROKIT_CONFIG := debug
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: all repeat
repeat:
	$(MAKE) all BUILD_DIR=$(CURDIR)/build-repeat BRD_COUNT=100

.DEFAULT_GOAL := all
all:
	@test -f "$(SOEM)/build/include/soem/ec_options.h" || { echo "Configure SOEM first (see README.md)"; exit 1; }
	@test -f "$(SDDF)/tools/make/sddf.mk" && test -x "$(MICROKIT_SDK)/bin/microkit"
	mkdir -p $(BUILD_DIR)
	$(MAKE) -C $(BUILD_DIR) -f ../guest.mk loader.img
