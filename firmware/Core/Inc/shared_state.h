// Core/Inc/shared_state.h
#pragma once
#include "FreeRTOS.h"
#include "queue.h"
#include "semphr.h"
#include <stdint.h>

typedef enum { MODE_BEFORE = 0, MODE_AFTER = 1 } OptMode;
extern volatile OptMode   g_mode;

extern QueueHandle_t      xSensorQueue;   // uint32_t ADC values, depth 4
extern SemaphoreHandle_t  xSharedMutex;   // mutex shared by ControlTask and CommsTask

extern volatile uint32_t  g_response_us;  // queue-post to ControlTask wake latency
extern volatile uint32_t  g_send_cycles;  // DWT timestamp written by SensorTask before xQueueSend
