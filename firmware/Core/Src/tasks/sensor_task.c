// Core/Src/tasks/sensor_task.c
#include "tasks/sensor_task.h"
#include "shared_state.h"
#include "metrics.h"
#include "FreeRTOS.h"
#include "task.h"
#include "queue.h"
#include <stdlib.h>

static uint32_t simulate_adc(void) {
    static uint32_t counter = 0;
    return (counter++ % 1000) + (uint32_t)(rand() % 20);
}

void SensorTask(void *argument) {
    (void)argument;
    srand((unsigned int)xTaskGetTickCount());
    uint32_t value;
    for (;;) {
        value = simulate_adc();
        g_send_cycles = metrics_get_cycles();
        xQueueSend(xSensorQueue, &value, portMAX_DELAY);
        vTaskDelay(pdMS_TO_TICKS(10));
    }
}
