// Core/Src/metrics.c
#include "metrics.h"
#include "stm32f4xx.h"

// Definitions for the context-switch trace macros in FreeRTOSConfig.h
volatile uint32_t g_switch_out_cycles = 0;
volatile uint32_t g_latency_us        = 0;

void metrics_init(void) {
    CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
    DWT->CYCCNT = 0;
    DWT->CTRL  |= DWT_CTRL_CYCCNTENA_Msk;
}

uint32_t metrics_get_cycles(void) {
    return DWT->CYCCNT;
}

// SystemCoreClock = 180000000 on Nucleo-F446RE
uint32_t metrics_cycles_to_us(uint32_t cycles) {
    return cycles / (SystemCoreClock / 1000000U);
}
