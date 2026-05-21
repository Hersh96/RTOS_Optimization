# freertos.c USER CODE Patches

After CubeMX generates `Core/Src/freertos.c`, add the following code to the indicated USER CODE sections.

## USER CODE BEGIN Variables

```c
#include "shared_state.h"
#include "tasks/idle_monitor.h"
#include "tasks/sensor_task.h"
#include "tasks/control_task.h"
#include "tasks/comms_task.h"
#include "tasks/logger_task.h"

volatile OptMode   g_mode        = MODE_BEFORE;
QueueHandle_t      xSensorQueue  = NULL;
SemaphoreHandle_t  xSharedMutex  = NULL;
volatile uint32_t  g_response_us = 0;
volatile uint32_t  g_send_cycles = 0;
```

## USER CODE BEGIN RTOS_QUEUES

```c
xSensorQueue = xQueueCreate(4, sizeof(uint32_t));
xSharedMutex = xSemaphoreCreateMutex();
configASSERT(xSensorQueue != NULL);
configASSERT(xSharedMutex != NULL);
```

## USER CODE BEGIN RTOS_THREADS

```c
xTaskCreate(SensorTask,  "Sensor",  256, NULL, 2, NULL);  // medium — can preempt CommsTask
xTaskCreate(ControlTask, "Control", 256, NULL, 3, NULL);  // high — blocked by mutex inversion
xTaskCreate(CommsTask,   "Comms",   256, NULL, 1, NULL);  // low — holds mutex too long
xTaskCreate(LoggerTask,  "Logger",  512, NULL, 1, NULL);  // lowest
```

## USER CODE BEGIN Application

```c
void vApplicationStackOverflowHook(TaskHandle_t xTask, char *pcTaskName) {
    (void)xTask; (void)pcTaskName;
    taskDISABLE_INTERRUPTS();
    for (;;);
}
```
