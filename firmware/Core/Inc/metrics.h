// Core/Inc/metrics.h
#pragma once
#include <stdint.h>

// Nucleo-F446RE runs at 180 MHz — 180 cycles per microsecond
#define PROF_CYCLES_PER_US  180U

void     metrics_init(void);
uint32_t metrics_get_cycles(void);
uint32_t metrics_cycles_to_us(uint32_t cycles);

extern volatile uint32_t g_switch_out_cycles;
extern volatile uint32_t g_latency_us;
