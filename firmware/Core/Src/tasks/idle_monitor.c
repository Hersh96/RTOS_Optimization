// Core/Src/tasks/idle_monitor.c
#include "tasks/idle_monitor.h"
#include "main.h"
#include "FreeRTOS.h"
#include "task.h"

volatile uint32_t g_idle_ticks = 0;

void vApplicationIdleHook(void) {
    g_idle_ticks++;
    // Toggle LD2 every 500 idle ticks — faster blink = more idle time
    if (g_idle_ticks % 500 == 0) {
        HAL_GPIO_TogglePin(LD2_GPIO_Port, LD2_Pin);
    }
}
