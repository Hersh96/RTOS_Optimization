// Core/Inc/uart_protocol.h
#pragma once
#include <stdint.h>

typedef struct {
    uint32_t    uptime_ms;
    const char *phase;       // "before" or "after"
    uint8_t     cpu_sensor;
    uint8_t     cpu_control;
    uint8_t     cpu_comms;
    uint8_t     cpu_logger;
    uint8_t     cpu_idle;
    uint32_t    latency_us;
    uint32_t    response_us;
    uint16_t    hwm_sensor;
    uint16_t    hwm_control;
    uint16_t    hwm_comms;
    uint16_t    hwm_logger;
} MetricsFrame;

void uart_protocol_send(const MetricsFrame *frame);
