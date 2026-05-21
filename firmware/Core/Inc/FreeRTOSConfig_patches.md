# FreeRTOSConfig.h Patches

After CubeMX generates `Core/Inc/FreeRTOSConfig.h`, add the following inside the `/* USER CODE BEGIN Defines */` block:

```c
#include "metrics.h"
#define configGENERATE_RUN_TIME_STATS           1
#define configUSE_TRACE_FACILITY                1
#define configUSE_STATS_FORMATTING_FUNCS        1
#define configUSE_IDLE_HOOK                     1
#define configUSE_TICK_HOOK                     0
#define configCHECK_FOR_STACK_OVERFLOW          2

#define portCONFIGURE_TIMER_FOR_RUN_TIME_STATS() vConfigureTimerForRunTimeStats()
#define portGET_RUN_TIME_COUNTER_VALUE()         ulGetRunTimeCounterValue()

/* Context-switch latency measurement via DWT */
extern volatile uint32_t g_switch_out_cycles;
extern volatile uint32_t g_latency_us;
#define traceTASK_SWITCHED_OUT() \
    do { g_switch_out_cycles = DWT->CYCCNT; } while(0)
#define traceTASK_SWITCHED_IN() \
    do { g_latency_us = (DWT->CYCCNT - g_switch_out_cycles) / PROF_CYCLES_PER_US; } while(0)
```

Also verify these are present (CubeMX usually generates them):
```c
#define configUSE_MUTEXES       1
#define configUSE_PREEMPTION    1
#define configTICK_RATE_HZ      ((TickType_t)1000)
#define configMAX_PRIORITIES    5
#define configTOTAL_HEAP_SIZE   ((size_t)(32 * 1024))
```
