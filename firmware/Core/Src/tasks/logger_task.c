// Core/Src/tasks/logger_task.c
#include "tasks/logger_task.h"
#include "shared_state.h"
#include "uart_protocol.h"
#include "metrics.h"
#include "FreeRTOS.h"
#include "task.h"
#include <string.h>

#define MAX_TASKS 8

void LoggerTask(void *argument) {
    (void)argument;
    TaskStatus_t task_buf[MAX_TASKS];
    uint32_t     total_runtime;
    MetricsFrame frame;

    for (;;) {
        vTaskDelay(pdMS_TO_TICKS(1000));

        UBaseType_t count = uxTaskGetSystemState(task_buf, MAX_TASKS, &total_runtime);
        memset(&frame, 0, sizeof(frame));
        frame.uptime_ms   = xTaskGetTickCount() * portTICK_PERIOD_MS;
        frame.phase       = (g_mode == MODE_BEFORE) ? "before" : "after";
        frame.latency_us  = g_latency_us;
        frame.response_us = g_response_us;

        for (UBaseType_t i = 0; i < count; i++) {
            TaskStatus_t *t = &task_buf[i];
            uint8_t  cpu = (total_runtime > 0)
                ? (uint8_t)((t->ulRunTimeCounter * 100UL) / total_runtime) : 0;
            uint16_t hwm = (uint16_t)(t->usStackHighWaterMark * sizeof(StackType_t));

            if      (strncmp(t->pcTaskName, "Sensor",  6) == 0) { frame.cpu_sensor  = cpu; frame.hwm_sensor  = hwm; }
            else if (strncmp(t->pcTaskName, "Control", 7) == 0) { frame.cpu_control = cpu; frame.hwm_control = hwm; }
            else if (strncmp(t->pcTaskName, "Comms",   5) == 0) { frame.cpu_comms   = cpu; frame.hwm_comms   = hwm; }
            else if (strncmp(t->pcTaskName, "Logger",  6) == 0) { frame.cpu_logger  = cpu; frame.hwm_logger  = hwm; }
            else if (strncmp(t->pcTaskName, "IDLE",    4) == 0) { frame.cpu_idle    = cpu; }
        }

        uart_protocol_send(&frame);
    }
}
