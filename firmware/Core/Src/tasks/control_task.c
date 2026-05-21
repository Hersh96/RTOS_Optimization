// Core/Src/tasks/control_task.c
#include "tasks/control_task.h"
#include "shared_state.h"
#include "metrics.h"
#include "FreeRTOS.h"
#include "task.h"
#include "queue.h"
#include "semphr.h"

static float s_integral   = 0.0f;
static float s_prev_error = 0.0f;

static float mock_pid(float setpoint, float measurement) {
    const float Kp = 1.0f, Ki = 0.01f, Kd = 0.1f;
    float error      = setpoint - measurement;
    s_integral      += error * 0.01f;
    float derivative = (error - s_prev_error) / 0.01f;
    s_prev_error     = error;
    return Kp * error + Ki * s_integral + Kd * derivative;
}

void ControlTask(void *argument) {
    (void)argument;
    uint32_t sensor_value;
    for (;;) {
        if (xQueueReceive(xSensorQueue, &sensor_value, portMAX_DELAY) == pdTRUE) {
            // 32-bit write on Cortex-M4 is atomic; data race with LoggerTask is accepted simplification
            g_response_us = metrics_cycles_to_us(metrics_get_cycles() - g_send_cycles);
            xSemaphoreTake(xSharedMutex, portMAX_DELAY);
            float output = mock_pid(500.0f, (float)sensor_value);
            (void)output;
            xSemaphoreGive(xSharedMutex);
        }
    }
}
