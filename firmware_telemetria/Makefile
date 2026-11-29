# Firmware de telemetria — STM32F411CEU6 (WeAct Black Pill)
# Uso:  make deps   (baixa os headers CMSIS, uma vez)
#       make        (gera build/telemetria.elf/.bin/.hex, app em 0x08000000)
#       make flash  (grava pelo USB em modo DFU, com dfu-util)
#       make LOADER=hid   (app em 0x08004000, para o bootloader HID da WeAct;
#                          gera build_hid/telemetria.bin)

TARGET  = telemetria
ifeq ($(LOADER),hid)
  LDSCRIPT = stm32f411ce_hid.ld
  B        = build_hid
else
  LDSCRIPT = stm32f411ce.ld
  B        = build
endif
CC     = arm-none-eabi-gcc
OBJCOPY = arm-none-eabi-objcopy
SIZE    = arm-none-eabi-size

SRC = $(wildcard src/*.c)
OBJ = $(patsubst src/%.c,$(B)/%.o,$(SRC))

CPU   = -mcpu=cortex-m4 -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard
DEFS  = -DSTM32F411xE
INCS  = -Isrc -Ivendor/cmsis-device-f4/Include -Ivendor/cmsis-core/CMSIS/Core/Include
CFLAGS  = $(CPU) $(DEFS) $(INCS) -std=c11 -O2 -g -Wall -Wextra \
          -ffunction-sections -fdata-sections -fno-common -fsingle-precision-constant
LDFLAGS = $(CPU) -T$(LDSCRIPT) -nostartfiles --specs=nano.specs --specs=nosys.specs \
          -Wl,--gc-sections -Wl,-Map=$(B)/$(TARGET).map -lm

all: $(B)/$(TARGET).bin $(B)/$(TARGET).hex
	@$(SIZE) $(B)/$(TARGET).elf

$(B)/%.o: src/%.c src/*.h | $(B)
	$(CC) $(CFLAGS) -c $< -o $@

$(B)/$(TARGET).elf: $(OBJ)
	$(CC) $(OBJ) $(LDFLAGS) -o $@

$(B)/$(TARGET).bin: $(B)/$(TARGET).elf
	$(OBJCOPY) -O binary $< $@

$(B)/$(TARGET).hex: $(B)/$(TARGET).elf
	$(OBJCOPY) -O ihex $< $@

$(B):
	mkdir -p $(B)

deps:
	mkdir -p vendor
	git clone --depth 1 https://github.com/STMicroelectronics/cmsis-device-f4.git vendor/cmsis-device-f4
	git clone --depth 1 https://github.com/STMicroelectronics/cmsis-core.git vendor/cmsis-core

flash: $(B)/$(TARGET).bin
	dfu-util -a 0 -s 0x08000000:leave -D $(B)/$(TARGET).bin

clean:
	rm -rf build build_hid

.PHONY: all deps flash clean
