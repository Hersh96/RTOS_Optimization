// Core/Inc/metrics.h
#pragma once
#include <stdint.h>

void     metrics_init(void);
uint32_t metrics_get_cycles(void);
uint32_t metrics_cycles_to_us(uint32_t cycles);
