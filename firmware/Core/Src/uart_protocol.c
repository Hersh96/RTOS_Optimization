// Core/Src/uart_protocol.c
#include "uart_protocol.h"
#include "usart.h"
#include <stdio.h>

static char s_tx_buf[320];

void uart_protocol_send(const MetricsFrame *f) {
    int len = snprintf(s_tx_buf, sizeof(s_tx_buf),
        "{\"t\":%lu,\"phase\":\"%s\","
        "\"cpu\":{\"sensor\":%u,\"control\":%u,\"comms\":%u,\"logger\":%u,\"idle\":%u},"
        "\"latency_us\":%lu,\"response_us\":%lu,"
        "\"stack_hwm\":{\"sensor\":%u,\"control\":%u,\"comms\":%u,\"logger\":%u}}\r\n",
        (unsigned long)f->uptime_ms, f->phase,
        f->cpu_sensor, f->cpu_control, f->cpu_comms, f->cpu_logger, f->cpu_idle,
        (unsigned long)f->latency_us, (unsigned long)f->response_us,
        f->hwm_sensor, f->hwm_control, f->hwm_comms, f->hwm_logger);
    if (len <= 0 || len >= (int)sizeof(s_tx_buf)) return;
    HAL_UART_Transmit(&huart2, (uint8_t *)s_tx_buf, (uint16_t)len, 50);
}
