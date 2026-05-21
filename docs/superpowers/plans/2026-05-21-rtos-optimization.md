# FreeRTOS Multi-Task Workload Profiler — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a FreeRTOS profiler on STM32 Nucleo-F446RE that measures task CPU usage, context switch latency, and stack usage before/after 3 concrete optimizations, streaming results over UART to a Python dashboard that generates 4 comparison charts.

**Architecture:** Five FreeRTOS tasks simulate an embedded pipeline (sensor → control → comms + logger + idle monitor). A shared `g_mode` flag toggled by the blue USER button switches between unoptimized ("before") and optimized ("after") mutex behavior without reflashing. Opts 2 and 3 (tick rate + stack sizing) are applied as sequential code changes and a reflash. Metrics stream over USART2 as newline-delimited JSON; Python scripts parse these into CSVs and generate before/after charts.

**Tech Stack:** STM32CubeIDE, STM32CubeMX, FreeRTOS (CMSIS_V2 middleware), HAL (UART/TIM/GPIO), DWT cycle counter, Python 3 + pyserial + matplotlib + pytest

---

## File Map

### Firmware (`firmware/` — STM32CubeIDE project)

| File | Purpose |
|------|---------|
| `Core/Inc/metrics.h` | DWT cycle counter API |
| `Core/Src/metrics.c` | DWT init + timing helpers + context-switch globals |
| `Core/Inc/uart_protocol.h` | `MetricsFrame` struct + `uart_protocol_send` |
| `Core/Src/uart_protocol.c` | JSON serialization over USART2 |
| `Core/Inc/shared_state.h` | Global mode enum, queue/mutex/timing handles |
| `Core/Src/tasks/sensor_task.c` | Simulated ADC producer |
| `Core/Inc/tasks/sensor_task.h` | `SensorTask` prototype |
| `Core/Src/tasks/control_task.c` | PID consumer, `response_us` measurement |
| `Core/Inc/tasks/control_task.h` | `ControlTask` prototype |
| `Core/Src/tasks/comms_task.c` | Mutex holder — long in before-mode, short in after-mode |
| `Core/Inc/tasks/comms_task.h` | `CommsTask` prototype |
| `Core/Src/tasks/logger_task.c` | Runtime stats + stack HWM + JSON frame sender |
| `Core/Inc/tasks/logger_task.h` | `LoggerTask` prototype |
| `Core/Src/tasks/idle_monitor.c` | `vApplicationIdleHook` + LED heartbeat |
| `Core/Inc/tasks/idle_monitor.h` | `g_idle_ticks` extern |
| `Core/Src/freertos.c` | Global definitions, queue/mutex creation, task creation |
| `Core/Src/main.c` | `metrics_init()` call + button EXTI callback |
| `Core/Src/tim.c` | TIM2 runtime-stats counter |
| `Core/Inc/FreeRTOSConfig.h` | Runtime stats flags + context-switch trace macros |

### Python (`python/`)

| File | Purpose |
|------|---------|
| `python/requirements.txt` | pyserial, matplotlib, pytest |
| `python/collector.py` | UART reader → CSV writer |
| `python/plotter.py` | CSV reader → 4 matplotlib charts |
| `python/tests/test_collector.py` | Unit tests for `parse_frame` |
| `python/tests/test_plotter.py` | Unit tests for `load_csv`, `compute_cpu_means`, `compute_stack_means` |
| `python/.gitignore` | Ignore `data/` and `charts/` |

---

## Task 1: CubeMX Project Setup

**Files:**
- Create: `firmware/` (STM32CubeIDE project)

- [ ] **Step 1: Create new STM32CubeIDE project**

  Open STM32CubeIDE → File → New → STM32 Project.
  - Board selector tab: search `NUCLEO-F446RE`, select it, click Next.
  - Project name: `RTOS_Optimization_FW`
  - Location: `D:\Claude\Embedded\RTOS_Optimization\firmware`
  - Click Finish. Accept the prompt to open the `.ioc` configurator.

- [ ] **Step 2: Configure USART2**

  In the `.ioc` editor:
  - Connectivity → USART2 → Mode: `Asynchronous`
  - Baud Rate: `115200`, Word Length: `8 Bits`, Parity: `None`, Stop Bits: `1`
  - DMA Settings tab → Add → `USART2_TX`, Direction: Memory To Peripheral, Mode: Normal
  - NVIC Settings tab → enable `USART2 global interrupt`

  (USART2 TX=PA2, RX=PA3 are already routed to the ST-Link VCP on the Nucleo — no jumpers needed.)

- [ ] **Step 3: Configure TIM2 for FreeRTOS runtime stats**

  - Timers → TIM2 → Clock Source: `Internal Clock`
  - Prescaler: `179` (180 MHz ÷ 180 = 1 MHz)
  - Counter Period: `99` (1 MHz ÷ 100 = 10 kHz)
  - NVIC Settings → TIM2 global interrupt: enabled

- [ ] **Step 4: Configure USER button (PC13) as EXTI**

  - System Core → GPIO → find `PC13`
  - GPIO mode: `External Interrupt Mode with Falling edge trigger detection`
  - Pull-up/Pull-down: `No pull-up and no pull-down` (hardware pull-up on board)
  - NVIC → `EXTI line[15:10] interrupts`: enabled

  The green LD2 LED is on PA5 — confirm it is set as `GPIO_Output`.

- [ ] **Step 5: Configure FreeRTOS middleware**

  - Middleware → FreeRTOS → Interface: `CMSIS_V2`
  - Config parameters tab: leave defaults (edited manually in Task 2)
  - Tasks and Queues tab: leave empty (tasks created in code)

- [ ] **Step 6: Generate code**

  Project → Generate Code (Ctrl+Shift+G). Produces `main.c`, `freertos.c`, `tim.c`, `usart.c`, `gpio.c`, and the FreeRTOS middleware under `Middlewares/`.

- [ ] **Step 7: Verify the skeleton builds**

  Project → Build All. Expected: 0 errors, 0 warnings.

- [ ] **Step 8: Create task subdirectories**

  In STM32CubeIDE Project Explorer, right-click `Core/Src` → New → Folder → `tasks`. Repeat for `Core/Inc` → `tasks`.

  Then add the include path: right-click project → Properties → C/C++ Build → Settings → MCU GCC Compiler → Include paths → add `../Core/Inc/tasks`.

- [ ] **Step 9: Commit the generated skeleton**

  ```bash
  cd D:\Claude\Embedded\RTOS_Optimization
  git add firmware/
  git commit -m "feat: add CubeMX-generated FreeRTOS project skeleton"
  ```

---

## Task 2: FreeRTOS Runtime Stats + Context-Switch Trace

**Files:**
- Modify: `firmware/Core/Inc/FreeRTOSConfig.h`
- Modify: `firmware/Core/Src/tim.c`
- Modify: `firmware/Core/Inc/tim.h`

- [ ] **Step 1: Add runtime stats + trace flags to FreeRTOSConfig.h**

  Open `Core/Inc/FreeRTOSConfig.h`. Inside the `/* USER CODE BEGIN Defines */` block, add:

  ```c
  /* USER CODE BEGIN Defines */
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
      do { g_latency_us = (DWT->CYCCNT - g_switch_out_cycles) / 180U; } while(0)
  /* USER CODE END Defines */
  ```

  Also verify these are present (CubeMX usually generates them):
  ```c
  #define configUSE_MUTEXES       1
  #define configUSE_PREEMPTION    1
  #define configTICK_RATE_HZ      ((TickType_t)1000)
  #define configMAX_PRIORITIES    5
  #define configTOTAL_HEAP_SIZE   ((size_t)(32 * 1024))
  ```

- [ ] **Step 2: Add runtime stats functions to tim.h**

  Open `Core/Inc/tim.h`. In the `/* USER CODE BEGIN Prototypes */` section:

  ```c
  /* USER CODE BEGIN Prototypes */
  void     vConfigureTimerForRunTimeStats(void);
  uint32_t ulGetRunTimeCounterValue(void);
  /* USER CODE END Prototypes */
  ```

- [ ] **Step 3: Implement runtime stats functions in tim.c**

  Open `Core/Src/tim.c`. In `/* USER CODE BEGIN 1 */`:

  ```c
  /* USER CODE BEGIN 1 */
  static volatile uint32_t s_runtime_ticks = 0;

  void vConfigureTimerForRunTimeStats(void) {
      s_runtime_ticks = 0;
      HAL_TIM_Base_Start_IT(&htim2);
  }

  uint32_t ulGetRunTimeCounterValue(void) {
      return s_runtime_ticks;
  }
  /* USER CODE END 1 */
  ```

  Then add the TIM2 period callback in `/* USER CODE BEGIN 4 */` at the bottom of tim.c:

  ```c
  /* USER CODE BEGIN 4 */
  void HAL_TIM_PeriodElapsedCallback(HAL_TIM_HandleTypeDef *htim) {
      if (htim->Instance == TIM2) {
          s_runtime_ticks++;
      }
  }
  /* USER CODE END 4 */
  ```

- [ ] **Step 4: Build and verify**

  Project → Build All. Expected: 0 errors. (Warnings about undefined `g_switch_out_cycles` / `g_latency_us` are expected — defined in Task 3.)

- [ ] **Step 5: Commit**

  ```bash
  git add firmware/Core/Inc/FreeRTOSConfig.h firmware/Core/Src/tim.c firmware/Core/Inc/tim.h
  git commit -m "feat: configure FreeRTOS runtime stats via TIM2 and context-switch trace macros"
  ```

---

## Task 3: Metrics Module (DWT Cycle Counter)

**Files:**
- Create: `firmware/Core/Inc/metrics.h`
- Create: `firmware/Core/Src/metrics.c`
- Modify: `firmware/Core/Src/main.c`

- [ ] **Step 1: Create metrics.h**

  ```c
  // Core/Inc/metrics.h
  #pragma once
  #include <stdint.h>

  void     metrics_init(void);
  uint32_t metrics_get_cycles(void);
  uint32_t metrics_cycles_to_us(uint32_t cycles);
  ```

- [ ] **Step 2: Create metrics.c**

  ```c
  // Core/Src/metrics.c
  #include "metrics.h"
  #include "stm32f4xx.h"

  // Definitions for the context-switch trace macros in FreeRTOSConfig.h
  volatile uint32_t g_switch_out_cycles = 0;
  volatile uint32_t g_latency_us        = 0;

  void metrics_init(void) {
      CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
      DWT->CYCCNT = 0;
      DWT->CTRL  |= DWT_CTRL_CYCCNTENA_Msk;
  }

  uint32_t metrics_get_cycles(void) {
      return DWT->CYCCNT;
  }

  // SystemCoreClock = 180000000 on Nucleo-F446RE
  uint32_t metrics_cycles_to_us(uint32_t cycles) {
      return cycles / (SystemCoreClock / 1000000U);
  }
  ```

- [ ] **Step 3: Call metrics_init() in main.c**

  Open `Core/Src/main.c`. In the `/* USER CODE BEGIN Includes */` section:

  ```c
  /* USER CODE BEGIN Includes */
  #include "metrics.h"
  /* USER CODE END Includes */
  ```

  In `/* USER CODE BEGIN 2 */` (before `osKernelStart()`):

  ```c
  /* USER CODE BEGIN 2 */
  metrics_init();
  /* USER CODE END 2 */
  ```

- [ ] **Step 4: Build and verify**

  Project → Build All. Expected: 0 errors, 0 warnings.

- [ ] **Step 5: Commit**

  ```bash
  git add firmware/Core/Inc/metrics.h firmware/Core/Src/metrics.c firmware/Core/Src/main.c
  git commit -m "feat: add DWT cycle counter metrics module"
  ```

---

## Task 4: UART Protocol Module (JSON Serialization)

**Files:**
- Create: `firmware/Core/Inc/uart_protocol.h`
- Create: `firmware/Core/Src/uart_protocol.c`

- [ ] **Step 1: Create uart_protocol.h**

  ```c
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
  ```

- [ ] **Step 2: Create uart_protocol.c**

  ```c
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
      HAL_UART_Transmit(&huart2, (uint8_t *)s_tx_buf, (uint16_t)len, HAL_MAX_DELAY);
  }
  ```

- [ ] **Step 3: Build and verify**

  Project → Build All. Expected: 0 errors. (`huart2` is declared in CubeMX-generated `usart.h`.)

- [ ] **Step 4: Commit**

  ```bash
  git add firmware/Core/Inc/uart_protocol.h firmware/Core/Src/uart_protocol.c
  git commit -m "feat: add JSON UART protocol serializer"
  ```

---

## Task 5: Shared State Header + Global Definitions

**Files:**
- Create: `firmware/Core/Inc/shared_state.h`
- Modify: `firmware/Core/Src/freertos.c`

- [ ] **Step 1: Create shared_state.h**

  ```c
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

  extern volatile uint32_t  g_response_us;  // queue-post → ControlTask wake latency
  extern volatile uint32_t  g_send_cycles;  // DWT timestamp written by SensorTask before xQueueSend
  ```

- [ ] **Step 2: Define all globals and create queue + mutex in freertos.c**

  Open `Core/Src/freertos.c`. In `/* USER CODE BEGIN Variables */`:

  ```c
  /* USER CODE BEGIN Variables */
  #include "shared_state.h"

  volatile OptMode   g_mode        = MODE_BEFORE;
  QueueHandle_t      xSensorQueue  = NULL;
  SemaphoreHandle_t  xSharedMutex  = NULL;
  volatile uint32_t  g_response_us = 0;
  volatile uint32_t  g_send_cycles = 0;
  /* USER CODE END Variables */
  ```

  In `/* USER CODE BEGIN RTOS_QUEUES */`:

  ```c
  /* USER CODE BEGIN RTOS_QUEUES */
  xSensorQueue = xQueueCreate(4, sizeof(uint32_t));
  xSharedMutex = xSemaphoreCreateMutex();
  configASSERT(xSensorQueue != NULL);
  configASSERT(xSharedMutex != NULL);
  /* USER CODE END RTOS_QUEUES */
  ```

- [ ] **Step 3: Build and verify**

  Project → Build All. Expected: 0 errors.

- [ ] **Step 4: Commit**

  ```bash
  git add firmware/Core/Inc/shared_state.h firmware/Core/Src/freertos.c
  git commit -m "feat: add shared state header, global definitions, queue and mutex"
  ```

---

## Task 6: SensorTask

**Files:**
- Create: `firmware/Core/Inc/tasks/sensor_task.h`
- Create: `firmware/Core/Src/tasks/sensor_task.c`
- Modify: `firmware/Core/Src/freertos.c`

- [ ] **Step 1: Create sensor_task.h**

  ```c
  // Core/Inc/tasks/sensor_task.h
  #pragma once
  #include "FreeRTOS.h"
  #include "task.h"

  void SensorTask(void *argument);
  ```

- [ ] **Step 2: Create sensor_task.c**

  ```c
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
      uint32_t value;
      for (;;) {
          value = simulate_adc();
          g_send_cycles = metrics_get_cycles();
          xQueueSend(xSensorQueue, &value, portMAX_DELAY);
          vTaskDelay(pdMS_TO_TICKS(10));
      }
  }
  ```

- [ ] **Step 3: Register SensorTask in freertos.c**

  In `/* USER CODE BEGIN RTOS_THREADS */`:

  ```c
  /* USER CODE BEGIN RTOS_THREADS */
  #include "tasks/sensor_task.h"

  xTaskCreate(SensorTask, "Sensor", 256, NULL, 3, NULL);
  /* USER CODE END RTOS_THREADS */
  ```

- [ ] **Step 4: Build and verify**

  Project → Build All. Expected: 0 errors.

- [ ] **Step 5: Commit**

  ```bash
  git add firmware/Core/Inc/tasks/sensor_task.h firmware/Core/Src/tasks/sensor_task.c firmware/Core/Src/freertos.c
  git commit -m "feat: add SensorTask with simulated ADC and queue post"
  ```

---

## Task 7: ControlTask

**Files:**
- Create: `firmware/Core/Inc/tasks/control_task.h`
- Create: `firmware/Core/Src/tasks/control_task.c`
- Modify: `firmware/Core/Src/freertos.c`

- [ ] **Step 1: Create control_task.h**

  ```c
  // Core/Inc/tasks/control_task.h
  #pragma once
  #include "FreeRTOS.h"
  #include "task.h"

  void ControlTask(void *argument);
  ```

- [ ] **Step 2: Create control_task.c**

  ```c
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
              g_response_us = metrics_cycles_to_us(metrics_get_cycles() - g_send_cycles);
              xSemaphoreTake(xSharedMutex, portMAX_DELAY);
              float output = mock_pid(500.0f, (float)sensor_value);
              (void)output;
              xSemaphoreGive(xSharedMutex);
          }
      }
  }
  ```

- [ ] **Step 3: Add ControlTask creation in freertos.c**

  After the existing `xTaskCreate(SensorTask, ...)` line, add:

  ```c
  #include "tasks/control_task.h"
  xTaskCreate(ControlTask, "Control", 256, NULL, 3, NULL);
  ```

- [ ] **Step 4: Build and verify**

  Project → Build All. Expected: 0 errors.

- [ ] **Step 5: Commit**

  ```bash
  git add firmware/Core/Inc/tasks/control_task.h firmware/Core/Src/tasks/control_task.c firmware/Core/Src/freertos.c
  git commit -m "feat: add ControlTask with PID, mutex, and response_us measurement"
  ```

---

## Task 8: CommsTask (deliberate mutex starvation in before-mode)

**Files:**
- Create: `firmware/Core/Inc/tasks/comms_task.h`
- Create: `firmware/Core/Src/tasks/comms_task.c`
- Modify: `firmware/Core/Src/freertos.c`

- [ ] **Step 1: Create comms_task.h**

  ```c
  // Core/Inc/tasks/comms_task.h
  #pragma once
  #include "FreeRTOS.h"
  #include "task.h"

  void CommsTask(void *argument);
  ```

- [ ] **Step 2: Create comms_task.c**

  The deliberate bug: in `MODE_BEFORE`, CommsTask holds `xSharedMutex` for 80 ms while doing slow "formatting" work (simulated with `vTaskDelay`). ControlTask is blocked waiting for the same mutex, causing its `response_us` to spike.

  In `MODE_AFTER`, formatting moves outside the mutex — held only 2 ms for the data copy.

  ```c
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
  ```

- [ ] **Step 3: Add CommsTask creation in freertos.c**

  ```c
  #include "tasks/comms_task.h"
  xTaskCreate(CommsTask, "Comms", 256, NULL, 2, NULL);
  ```

- [ ] **Step 4: Build and verify**

  Project → Build All. Expected: 0 errors.

- [ ] **Step 5: Commit**

  ```bash
  git add firmware/Core/Inc/tasks/comms_task.h firmware/Core/Src/tasks/comms_task.c firmware/Core/Src/freertos.c
  git commit -m "feat: add CommsTask with deliberate mutex starvation in before-mode"
  ```

---

## Task 9: LoggerTask (Runtime Stats + Stack HWM + JSON Frame)

**Files:**
- Create: `firmware/Core/Inc/tasks/logger_task.h`
- Create: `firmware/Core/Src/tasks/logger_task.c`
- Modify: `firmware/Core/Src/freertos.c`

- [ ] **Step 1: Create logger_task.h**

  ```c
  // Core/Inc/tasks/logger_task.h
  #pragma once
  #include "FreeRTOS.h"
  #include "task.h"

  void LoggerTask(void *argument);
  ```

- [ ] **Step 2: Create logger_task.c**

  `uxTaskGetSystemState` returns machine-readable per-task stats (CPU time counter + stack HWM). We parse by task name string to fill the `MetricsFrame`.

  ```c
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
  ```

- [ ] **Step 3: Add LoggerTask creation in freertos.c**

  ```c
  #include "tasks/logger_task.h"
  xTaskCreate(LoggerTask, "Logger", 512, NULL, 1, NULL);
  ```

  (Logger gets 512 words — it calls `uxTaskGetSystemState` and `uart_protocol_send`, which use significant stack.)

- [ ] **Step 4: Build and verify**

  Project → Build All. Expected: 0 errors.

- [ ] **Step 5: Commit**

  ```bash
  git add firmware/Core/Inc/tasks/logger_task.h firmware/Core/Src/tasks/logger_task.c firmware/Core/Src/freertos.c
  git commit -m "feat: add LoggerTask with runtime stats, stack HWM, and JSON UART output"
  ```

---

## Task 10: IdleMonitor (Idle Hook + LED Heartbeat)

**Files:**
- Create: `firmware/Core/Inc/tasks/idle_monitor.h`
- Create: `firmware/Core/Src/tasks/idle_monitor.c`
- Modify: `firmware/Core/Src/freertos.c`

- [ ] **Step 1: Create idle_monitor.h**

  ```c
  // Core/Inc/tasks/idle_monitor.h
  #pragma once
  #include <stdint.h>

  extern volatile uint32_t g_idle_ticks;
  ```

- [ ] **Step 2: Create idle_monitor.c**

  FreeRTOS calls `vApplicationIdleHook()` every idle cycle when `configUSE_IDLE_HOOK = 1` (set in Task 2).

  ```c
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
  ```

  (`LD2_GPIO_Port` and `LD2_Pin` are generated by CubeMX for the PA5 LED. If your `.ioc` used a different label, check `main.h` for the correct macro names.)

- [ ] **Step 3: Add stack-overflow hook in freertos.c**

  In `/* USER CODE BEGIN Application */`:

  ```c
  /* USER CODE BEGIN Application */
  #include "tasks/idle_monitor.h"

  void vApplicationStackOverflowHook(TaskHandle_t xTask, char *pcTaskName) {
      (void)xTask; (void)pcTaskName;
      taskDISABLE_INTERRUPTS();
      for (;;);  // halt — attach debugger and inspect pcTaskName
  }
  /* USER CODE END Application */
  ```

- [ ] **Step 4: Build and verify**

  Project → Build All. Expected: 0 errors.

- [ ] **Step 5: Commit**

  ```bash
  git add firmware/Core/Inc/tasks/idle_monitor.h firmware/Core/Src/tasks/idle_monitor.c firmware/Core/Src/freertos.c
  git commit -m "feat: add idle hook for idle-tick counting and LED heartbeat"
  ```

---

## Task 11: Button ISR for Mode Switching

**Files:**
- Modify: `firmware/Core/Src/main.c`

- [ ] **Step 1: Add EXTI callback in main.c**

  Open `Core/Src/main.c`. In `/* USER CODE BEGIN Includes */`:

  ```c
  /* USER CODE BEGIN Includes */
  #include "metrics.h"
  #include "shared_state.h"
  /* USER CODE END Includes */
  ```

  In `/* USER CODE BEGIN 4 */`:

  ```c
  /* USER CODE BEGIN 4 */
  void HAL_GPIO_EXTI_Callback(uint16_t GPIO_Pin) {
      if (GPIO_Pin == B1_Pin) {   // B1_Pin is CubeMX's label for PC13
          g_mode = (g_mode == MODE_BEFORE) ? MODE_AFTER : MODE_BEFORE;
      }
  }
  /* USER CODE END 4 */
  ```

  If `B1_Pin` is not defined in your generated `main.h`, use `GPIO_PIN_13` instead.

- [ ] **Step 2: Build and verify**

  Project → Build All. Expected: 0 errors.

- [ ] **Step 3: Commit**

  ```bash
  git add firmware/Core/Src/main.c
  git commit -m "feat: add USER button ISR to toggle before/after optimization mode"
  ```

---

## Task 12: Flash and Verify "Before" UART Output

No new code — flash and verify the full pipeline works before collecting data.

- [ ] **Step 1: Flash the firmware**

  STM32CubeIDE → Run → Run (or Run → Debug). The ST-Link programs over USB automatically.

- [ ] **Step 2: Find your COM port**

  Windows → Device Manager → Ports (COM & LPT) → look for `STMicroelectronics STLink Virtual COM Port (COMx)`. Note the COM number (e.g., `COM5`).

- [ ] **Step 3: Open a serial terminal**

  Use STM32CubeIDE's built-in terminal (Window → Show View → Other → Terminal) or PuTTY:
  - Port: your COM number, Baud: `115200`, 8N1

- [ ] **Step 4: Verify JSON output arrives at 1 Hz**

  Expected output (one line per second):
  ```
  {"t":5432,"phase":"before","cpu":{"sensor":5,"control":30,"comms":45,"logger":2,"idle":18},"latency_us":3,"response_us":81200,"stack_hwm":{"sensor":320,"control":240,"comms":180,"logger":160}}
  ```

  Key checks:
  - `phase` is `"before"`
  - `response_us` is large (>50000 µs) — mutex starvation is working
  - All CPU values are present and non-zero
  - All `stack_hwm` values are non-zero

- [ ] **Step 5: Press the USER button and verify mode switch**

  `phase` should change to `"after"` and `response_us` should drop below 5000 µs.

- [ ] **Step 6: Commit any fixes**

  ```bash
  git add -A
  git commit -m "fix: firmware verified working on hardware — UART JSON output correct"
  ```

---

## Task 13: Apply Optimization 2 — Tick Rate (1000 → 500 Hz)

**Files:**
- Modify: `firmware/Core/Inc/FreeRTOSConfig.h`
- Modify: `firmware/Core/Src/tim.c`

- [ ] **Step 1: Lower tick rate in FreeRTOSConfig.h**

  Change:
  ```c
  #define configTICK_RATE_HZ   ((TickType_t)1000)
  ```
  To:
  ```c
  #define configTICK_RATE_HZ   ((TickType_t)500)
  ```

- [ ] **Step 2: Update TIM2 to 5 kHz (10× the new tick rate)**

  In `MX_TIM2_Init()` inside `Core/Src/tim.c`, find the `htim2.Init.Period` assignment and change it to:

  ```c
  htim2.Init.Prescaler = (180 - 1);   // 1 MHz
  htim2.Init.Period    = (200 - 1);   // 1 MHz / 200 = 5 kHz  (was 99 for 10 kHz)
  ```

  If CubeMX ever regenerates tim.c, re-apply this change or set Counter Period = 199 in the `.ioc` file.

- [ ] **Step 3: Rebuild, flash, verify idle CPU increases**

  Flash and open the serial terminal. Compare `cpu.idle` to the Task 12 baseline — expect ~2–3 percentage points increase.

- [ ] **Step 4: Commit**

  ```bash
  git add firmware/Core/Inc/FreeRTOSConfig.h firmware/Core/Src/tim.c
  git commit -m "opt: lower FreeRTOS tick rate 1000->500 Hz to reduce scheduler overhead"
  ```

---

## Task 14: Apply Optimization 3 — Right-Size Task Stacks

**Files:**
- Modify: `firmware/Core/Src/freertos.c`

- [ ] **Step 1: Read stack HWM values from the UART stream**

  From `stack_hwm` in the JSON frames collected during Task 12, note the values for each task. These are the minimum free bytes remaining on each stack.

  Example (your values will differ — use yours):
  | Task | `stack_hwm` (free bytes) | Allocated (words×4) | Peak used | +20% margin | New stack (words) |
  |------|--------------------------|---------------------|-----------|-------------|-------------------|
  | Sensor | 320 | 256×4=1024 | 704 | 845 | 212 → **224** |
  | Control | 240 | 256×4=1024 | 784 | 941 | 236 → **256** |
  | Comms | 180 | 256×4=1024 | 844 | 1013 | 254 → **256** |
  | Logger | 160 | 512×4=2048 | 1888 | 2266 | 567 → **576** |

  Formula: `new_words = ceil((allocated_bytes - hwm_bytes) * 1.2 / 4)`, rounded up to next multiple of 32.

- [ ] **Step 2: Update stack sizes in freertos.c**

  Replace the `xTaskCreate` calls with your calculated values (below uses the example — substitute your own):

  ```c
  xTaskCreate(SensorTask,  "Sensor",  224, NULL, 3, NULL);
  xTaskCreate(ControlTask, "Control", 256, NULL, 3, NULL);
  xTaskCreate(CommsTask,   "Comms",   256, NULL, 2, NULL);
  xTaskCreate(LoggerTask,  "Logger",  576, NULL, 1, NULL);
  ```

- [ ] **Step 3: Rebuild and flash — verify no stack overflow**

  Run for at least 60 seconds. The board must not halt (the `vApplicationStackOverflowHook` added in Task 10 will freeze it if any stack overflows).

- [ ] **Step 4: Commit**

  ```bash
  git add firmware/Core/Src/freertos.c
  git commit -m "opt: right-size task stacks based on measured high-water marks"
  ```

---

## Task 15: Python Collector

**Files:**
- Create: `python/requirements.txt`
- Create: `python/collector.py`
- Create: `python/tests/__init__.py`
- Create: `python/tests/test_collector.py`
- Create: `python/.gitignore`

- [ ] **Step 1: Create requirements.txt**

  ```
  pyserial>=3.5
  matplotlib>=3.7
  pytest>=7.0
  ```

  Install:
  ```bash
  pip install -r python/requirements.txt
  ```

- [ ] **Step 2: Write the failing test**

  ```python
  # python/tests/test_collector.py
  import sys, os
  sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
  from collector import parse_frame

  SAMPLE = (
      '{"t":5432,"phase":"before",'
      '"cpu":{"sensor":12,"control":34,"comms":8,"logger":3,"idle":43},'
      '"latency_us":3,"response_us":82345,'
      '"stack_hwm":{"sensor":128,"control":96,"comms":210,"logger":64}}'
  )

  def test_parse_frame_returns_flat_dict():
      row = parse_frame(SAMPLE)
      assert row is not None
      assert row['phase'] == 'before'
      assert row['cpu_sensor'] == 12
      assert row['cpu_idle'] == 43
      assert row['response_us'] == 82345
      assert row['hwm_comms'] == 210

  def test_parse_frame_returns_none_on_invalid():
      assert parse_frame("not json") is None
      assert parse_frame("") is None
  ```

- [ ] **Step 3: Run test — confirm it fails**

  ```bash
  cd python
  pytest tests/test_collector.py -v
  ```
  Expected: `ImportError: cannot import name 'parse_frame' from 'collector'`

- [ ] **Step 4: Create collector.py**

  ```python
  # python/collector.py
  import json, csv, os, sys

  DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')

  def parse_frame(line: str):
      """Parse one JSON UART frame into a flat dict. Returns None on failure."""
      try:
          obj = json.loads(line.strip())
          return {
              't':           obj['t'],
              'phase':       obj['phase'],
              'cpu_sensor':  obj['cpu']['sensor'],
              'cpu_control': obj['cpu']['control'],
              'cpu_comms':   obj['cpu']['comms'],
              'cpu_logger':  obj['cpu']['logger'],
              'cpu_idle':    obj['cpu']['idle'],
              'latency_us':  obj['latency_us'],
              'response_us': obj['response_us'],
              'hwm_sensor':  obj['stack_hwm']['sensor'],
              'hwm_control': obj['stack_hwm']['control'],
              'hwm_comms':   obj['stack_hwm']['comms'],
              'hwm_logger':  obj['stack_hwm']['logger'],
          }
      except (json.JSONDecodeError, KeyError):
          return None

  FIELDNAMES = [
      't', 'phase',
      'cpu_sensor', 'cpu_control', 'cpu_comms', 'cpu_logger', 'cpu_idle',
      'latency_us', 'response_us',
      'hwm_sensor', 'hwm_control', 'hwm_comms', 'hwm_logger',
  ]

  def main(port: str):
      import serial
      os.makedirs(DATA_DIR, exist_ok=True)
      files = {
          'before': open(os.path.join(DATA_DIR, 'data_before.csv'), 'w', newline=''),
          'after':  open(os.path.join(DATA_DIR, 'data_after.csv'),  'w', newline=''),
      }
      writers = {p: csv.DictWriter(f, fieldnames=FIELDNAMES) for p, f in files.items()}
      for w in writers.values():
          w.writeheader()

      print(f"Collecting on {port}. Press USER button on board to toggle phase. Ctrl-C to stop.")
      ser = serial.Serial(port, 115200, timeout=2)
      frames = 0
      try:
          while True:
              raw = ser.readline().decode('utf-8', errors='ignore')
              row = parse_frame(raw)
              if row:
                  phase = row['phase']
                  if phase in writers:
                      writers[phase].writerow(row)
                  frames += 1
                  print(f"\r{frames} frames  phase={phase}  response_us={row['response_us']}   ", end='')
      except KeyboardInterrupt:
          print(f"\nDone. {frames} frames collected.")
      finally:
          ser.close()
          for f in files.values():
              f.close()

  if __name__ == '__main__':
      if len(sys.argv) < 2:
          print("Usage: python collector.py COM3")
          sys.exit(1)
      main(sys.argv[1])
  ```

- [ ] **Step 5: Run tests — confirm they pass**

  ```bash
  pytest tests/test_collector.py -v
  ```
  Expected: `2 passed`

- [ ] **Step 6: Create .gitignore and __init__.py**

  `python/.gitignore`:
  ```
  data/
  charts/
  __pycache__/
  *.pyc
  ```

  `python/tests/__init__.py`: (empty file)

- [ ] **Step 7: Commit**

  ```bash
  git add python/requirements.txt python/collector.py python/tests/ python/.gitignore
  git commit -m "feat: add UART collector with JSON parsing and CSV output"
  ```

---

## Task 16: Python Plotter (4 Charts)

**Files:**
- Create: `python/plotter.py`
- Create: `python/tests/test_plotter.py`

- [ ] **Step 1: Write the failing tests**

  ```python
  # python/tests/test_plotter.py
  import sys, os, io
  sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
  from plotter import load_csv, compute_cpu_means, compute_stack_means

  BEFORE_CSV = """t,phase,cpu_sensor,cpu_control,cpu_comms,cpu_logger,cpu_idle,latency_us,response_us,hwm_sensor,hwm_control,hwm_comms,hwm_logger
  1000,before,12,34,8,3,43,3,82345,128,96,210,64
  2000,before,11,33,9,4,43,3,80100,128,96,210,64
  """

  AFTER_CSV = """t,phase,cpu_sensor,cpu_control,cpu_comms,cpu_logger,cpu_idle,latency_us,response_us,hwm_sensor,hwm_control,hwm_comms,hwm_logger
  3000,after,12,14,8,3,63,3,4200,128,96,210,64
  4000,after,11,13,9,4,63,3,3900,128,96,210,64
  """

  def test_load_csv_returns_rows():
      rows = load_csv(io.StringIO(BEFORE_CSV))
      assert len(rows) == 2
      assert rows[0]['phase'] == 'before'
      assert int(rows[0]['cpu_control']) == 34

  def test_compute_cpu_means():
      rows = load_csv(io.StringIO(BEFORE_CSV))
      means = compute_cpu_means(rows)
      assert means['sensor']  == 11.5
      assert means['control'] == 33.5
      assert means['idle']    == 43.0

  def test_compute_stack_means():
      rows = load_csv(io.StringIO(BEFORE_CSV))
      means = compute_stack_means(rows)
      assert means['comms'] == 210.0
  ```

- [ ] **Step 2: Run tests — confirm they fail**

  ```bash
  pytest tests/test_plotter.py -v
  ```
  Expected: `ImportError: cannot import name 'load_csv' from 'plotter'`

- [ ] **Step 3: Create plotter.py**

  ```python
  # python/plotter.py
  import csv, os, statistics
  import matplotlib
  matplotlib.use('Agg')
  import matplotlib.pyplot as plt

  DATA_DIR   = os.path.join(os.path.dirname(__file__), 'data')
  CHARTS_DIR = os.path.join(os.path.dirname(__file__), 'charts')
  BLUE  = '#2196F3'
  GREEN = '#4CAF50'

  def load_csv(source):
      if isinstance(source, str):
          with open(source, newline='') as f:
              return list(csv.DictReader(f))
      return list(csv.DictReader(source))

  def compute_cpu_means(rows):
      tasks = ['sensor', 'control', 'comms', 'logger', 'idle']
      return {t: statistics.mean(float(r[f'cpu_{t}']) for r in rows) for t in tasks}

  def compute_stack_means(rows):
      tasks = ['sensor', 'control', 'comms', 'logger']
      return {t: statistics.mean(float(r[f'hwm_{t}']) for r in rows) for t in tasks}

  def chart_cpu_utilization(before_rows, after_rows, out_path):
      tasks  = ['sensor', 'control', 'comms', 'logger', 'idle']
      labels = [t.capitalize() for t in tasks]
      b_vals = [compute_cpu_means(before_rows)[t] for t in tasks]
      a_vals = [compute_cpu_means(after_rows)[t]  for t in tasks]
      x = range(len(tasks))
      fig, ax = plt.subplots(figsize=(9, 5))
      bars_b = ax.bar([i - 0.2 for i in x], b_vals, 0.4, label='Before', color=BLUE)
      bars_a = ax.bar([i + 0.2 for i in x], a_vals, 0.4, label='After',  color=GREEN)
      ax.set_title('CPU Utilization per Task — Before vs After Optimization')
      ax.set_ylabel('CPU Usage (%)')
      ax.set_xticks(list(x))
      ax.set_xticklabels(labels)
      ax.set_ylim(0, 100)
      ax.legend()
      ax.bar_label(bars_b, fmt='%.0f%%', padding=2, fontsize=8)
      ax.bar_label(bars_a, fmt='%.0f%%', padding=2, fontsize=8)
      fig.tight_layout()
      fig.savefig(out_path, dpi=150)
      plt.close(fig)
      print(f"Saved: {out_path}")

  def chart_response_time(before_rows, after_rows, out_path):
      def series(rows):
          return ([float(r['t']) / 1000.0 for r in rows],
                  [float(r['response_us']) / 1000.0 for r in rows])
      bt, bv = series(before_rows)
      at, av = series(after_rows)
      fig, ax = plt.subplots(figsize=(10, 5))
      ax.plot(bt, bv, color=BLUE,  alpha=0.8, label='Before', linewidth=1.2)
      ax.plot(at, av, color=GREEN, alpha=0.8, label='After',  linewidth=1.2)
      ax.set_title('ControlTask Response Time — Before vs After (Priority Inversion Fix)')
      ax.set_xlabel('Uptime (s)')
      ax.set_ylabel('Response Time (ms)')
      ax.legend()
      fig.tight_layout()
      fig.savefig(out_path, dpi=150)
      plt.close(fig)
      print(f"Saved: {out_path}")

  def chart_latency_histogram(before_rows, after_rows, out_path):
      b_vals = [float(r['latency_us']) for r in before_rows if float(r['latency_us']) > 0]
      a_vals = [float(r['latency_us']) for r in after_rows  if float(r['latency_us']) > 0]
      fig, ax = plt.subplots(figsize=(8, 5))
      ax.hist(b_vals, bins=20, alpha=0.6, color=BLUE,  label='Before (1000 Hz tick)')
      ax.hist(a_vals, bins=20, alpha=0.6, color=GREEN, label='After (500 Hz tick)')
      ax.set_title('Context Switch Latency Distribution — Before vs After Tick Rate Tuning')
      ax.set_xlabel('Latency (µs)')
      ax.set_ylabel('Count')
      ax.legend()
      fig.tight_layout()
      fig.savefig(out_path, dpi=150)
      plt.close(fig)
      print(f"Saved: {out_path}")

  def chart_stack_watermarks(before_rows, allocated_words, out_path):
      tasks  = ['sensor', 'control', 'comms', 'logger']
      labels = [t.capitalize() for t in tasks]
      alloc  = [w * 4 for w in allocated_words]   # words → bytes
      means  = compute_stack_means(before_rows)
      peak   = [means[t] for t in tasks]
      used   = [alloc[i] - peak[i] for i in range(len(tasks))]
      x = range(len(tasks))
      fig, ax = plt.subplots(figsize=(8, 5))
      ax.bar(x, alloc, label='Allocated', color='#9E9E9E', alpha=0.5)
      ax.bar(x, used,  label='Peak Used', color=BLUE, alpha=0.9)
      ax.set_title('Task Stack Usage — Allocated vs Peak Used (Before Right-Sizing)')
      ax.set_ylabel('Bytes')
      ax.set_xticks(list(x))
      ax.set_xticklabels(labels)
      ax.legend()
      fig.tight_layout()
      fig.savefig(out_path, dpi=150)
      plt.close(fig)
      print(f"Saved: {out_path}")

  def main():
      before_path = os.path.join(DATA_DIR, 'data_before.csv')
      after_path  = os.path.join(DATA_DIR, 'data_after.csv')
      if not os.path.exists(before_path) or not os.path.exists(after_path):
          print("ERROR: run collector.py first to generate data_before.csv and data_after.csv")
          return
      os.makedirs(CHARTS_DIR, exist_ok=True)
      before_rows = load_csv(before_path)
      after_rows  = load_csv(after_path)
      print(f"Loaded {len(before_rows)} before rows, {len(after_rows)} after rows.")

      # Update allocated_words to match Task 14's final xTaskCreate values (sensor, control, comms, logger)
      allocated_words = [256, 256, 256, 512]

      chart_cpu_utilization(before_rows, after_rows,
                            os.path.join(CHARTS_DIR, '1_cpu_utilization.png'))
      chart_response_time(before_rows, after_rows,
                          os.path.join(CHARTS_DIR, '2_response_time.png'))
      chart_latency_histogram(before_rows, after_rows,
                              os.path.join(CHARTS_DIR, '3_latency_histogram.png'))
      chart_stack_watermarks(before_rows, allocated_words,
                             os.path.join(CHARTS_DIR, '4_stack_watermarks.png'))
      print(f"\nAll 4 charts saved to {CHARTS_DIR}/")

  if __name__ == '__main__':
      main()
  ```

- [ ] **Step 4: Run tests — confirm they pass**

  ```bash
  pytest tests/test_plotter.py -v
  ```
  Expected: `3 passed`

- [ ] **Step 5: Commit**

  ```bash
  git add python/plotter.py python/tests/test_plotter.py
  git commit -m "feat: add plotter with 4 before/after comparison charts"
  ```

---

## Task 17: End-to-End Data Collection and Chart Generation

No new code. Collect both datasets and generate the final portfolio charts.

- [ ] **Step 1: Flash the fully optimized firmware**

  Ensure Tasks 13 and 14 are committed and the firmware is built with 500 Hz tick rate and right-sized stacks.

- [ ] **Step 2: Collect data — "before" phase first**

  ```bash
  cd python
  python collector.py COM5   # replace COM5 with your port number
  ```

  Let it run with the board in `MODE_BEFORE` (default at power-on) for at least 60 seconds. You should see `response_us` values in the 50000–90000 range.

- [ ] **Step 3: Press the USER button to switch to "after" mode**

  The terminal display should immediately show `phase=after` and `response_us` dropping below 5000. Let it collect for another 60 seconds, then press Ctrl-C.

  Both `python/data/data_before.csv` and `python/data/data_after.csv` are now populated.

- [ ] **Step 4: Generate the 4 charts**

  ```bash
  python plotter.py
  ```

  Expected terminal output:
  ```
  Loaded 60 before rows, 60 after rows.
  Saved: .../charts/1_cpu_utilization.png
  Saved: .../charts/2_response_time.png
  Saved: .../charts/3_latency_histogram.png
  Saved: .../charts/4_stack_watermarks.png

  All 4 charts saved to .../python/charts/
  ```

- [ ] **Step 5: Verify each chart tells a clear story**

  Open `python/charts/` in Windows Explorer and check:
  - **Chart 1** (CPU utilization): `control` bar drops in "after"; `idle` increases
  - **Chart 2** (Response time): "before" line shows large spikes (>50 ms); "after" line is flat near 0
  - **Chart 3** (Latency histogram): "after" histogram is narrower or shifted
  - **Chart 4** (Stack watermarks): significant gap between gray (allocated) and blue (peak used) bars

- [ ] **Step 6: Commit charts to portfolio folder**

  ```bash
  mkdir portfolio
  cp python/charts/*.png portfolio/
  git add portfolio/
  git commit -m "docs: add optimization charts for portfolio"
  ```

---

## Summary

| Deliverable | Location |
|-------------|----------|
| FreeRTOS firmware (5 tasks, 3 optimizations) | `firmware/` |
| UART JSON telemetry | `uart_protocol.c` |
| Python UART collector | `python/collector.py` |
| Python chart generator | `python/plotter.py` |
| Pytest test suite | `python/tests/` |
| 4 before/after comparison charts (PNG) | `portfolio/` |
| Design spec | `docs/superpowers/specs/` |
| This plan | `docs/superpowers/plans/` |
