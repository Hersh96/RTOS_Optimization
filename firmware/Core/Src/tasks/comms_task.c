// Core/Src/tasks/comms_task.c
#include "tasks/comms_task.h"
#include "shared_state.h"
#include "FreeRTOS.h"
#include "task.h"
#include "semphr.h"

void CommsTask(void *argument) {
    (void)argument;
    for (;;) {
        if (g_mode == MODE_BEFORE) {
            // BUG: slow work happens inside the mutex (starves ControlTask)
            xSemaphoreTake(xSharedMutex, portMAX_DELAY);
            vTaskDelay(pdMS_TO_TICKS(80));
            xSemaphoreGive(xSharedMutex);
        } else {
            // FIXED: mutex held only for the fast 2 ms data copy
            xSemaphoreTake(xSharedMutex, portMAX_DELAY);
            vTaskDelay(pdMS_TO_TICKS(2));
            xSemaphoreGive(xSharedMutex);
            vTaskDelay(pdMS_TO_TICKS(78)); // remaining work outside mutex
        }
        vTaskDelay(pdMS_TO_TICKS(100));
    }
}
