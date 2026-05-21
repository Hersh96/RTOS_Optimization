# FreeRTOS Multi-Task Workload Profiler — Design Spec
**Date:** 2026-05-21  
**Board:** STM32 Nucleo-F446RE (Cortex-M4 @ 180 MHz, 128 KB RAM, 512 KB Flash)  
**RTOS:** FreeRTOS (via STM32CubeMX middleware)  
**Toolchain:** STM32CubeIDE + Python 3 (pyserial, matplotlib)

---

## 1. Goal

Build an RTOS workload profiler that demonstrates three concrete optimizations on a simulated embedded pipeline. Collect metrics before and after each optimization, then visualize the improvements as publication-quality charts. The project must be self-contained on a Nucleo-F446RE with no extra hardware beyond the USB cable.

---

## 2. Architecture

### 2.1 FreeRTOS Tasks

| Task | Priority | Period | Purpose |
|------|----------|--------|---------|
| SensorTask | HIGH (3) | 10 ms | Simulates ADC read; measures execution time via DWT; posts result to SensorQueue |
| ControlTask | HIGH (3) | event-driven | Reads SensorQueue; runs mock PID; measures queue-post→wake latency; acquires shared mutex |
| CommsTask | MEDIUM (2) | 100 ms | Holds shared mutex; formats + sends UART frame via DMA; deliberately holds mutex too long in unoptimized mode |
| LoggerTask | LOW (1) | 1000 ms | Calls `vTaskGetRunTimeStats`; collects stack high-water marks; serializes full JSON metric frame to UART |
| IdleMonitor | IDLE hook | continuous | Counts idle ticks; drives onboard LED blink rate proportional to CPU headroom |

### 2.2 Shared Resources

- **SensorQueue** — depth 4, `uint32_t` ADC values. Connects SensorTask → ControlTask.
- **SharedMutex** — `xSemaphoreCreateMutex()`. Acquired by ControlTask and CommsTask. In unoptimized mode, CommsTask holds it for 80 ms (starves ControlTask). Fixed by enabling `configUSE_MUTEXES` with priority inheritance.
- **UART TX** — single DMA channel, protected by a binary semaphore. All tasks funnel output through LoggerTask to avoid contention.

### 2.3 Timing Instrumentation

- **DWT Cycle Counter** — enabled in `metrics_init()`. Wraps `DWT->CYCCNT` for sub-microsecond task execution timing.
- **FreeRTOS Runtime Stats** — `configGENERATE_RUN_TIME_STATS = 1`, timer sourced from TIM2 at 10× the RTOS tick rate. Provides per-task CPU time accumulator read by `vTaskGetRunTimeStats`.
- **Stack watermarks** — `uxTaskGetStackHighWaterMark()` called per task in LoggerTask.

### 2.4 Mode Switching

The blue USER button (PC13, EXTI13) toggles `g_mode` between `MODE_BEFORE` and `MODE_AFTER` at runtime. No reflash required. The active mode is included in every JSON frame so the Python collector can label datasets correctly.

---

## 3. UART Protocol

LoggerTask sends one JSON frame per second at 115200 baud over USART2 (routed through ST-Link USB):

```json
{
  "t": 5432,
  "phase": "before",
  "cpu": { "sensor": 12, "control": 34, "comms": 8, "logger": 3, "idle": 43 },
  "latency_us": 47,
  "response_us": 312,
  "stack_hwm": { "sensor": 128, "control": 96, "comms": 210, "logger": 64 }
}
```

Fields:
- `t` — uptime in ms
- `phase` — `"before"` or `"after"` (reflects current mode)
- `cpu` — per-task CPU utilization % (sums to ~100)
- `latency_us` — measured context switch latency in microseconds
- `response_us` — measured SensorQueue post→ControlTask wake latency in microseconds
- `stack_hwm` — stack high-water mark in bytes (minimum free stack observed)

---

## 4. The Three Optimizations

### Optimization 1: Fix Priority Inversion (mutex)
- **Before:** `CommsTask` holds `SharedMutex` for 80 ms while doing UART formatting. `ControlTask` (same priority + higher functional importance) blocks waiting. Response time spikes to ~80 ms (~80,000 µs).
- **Fix:** Move UART formatting outside the mutex critical section. Mutex held only for the 2 ms data copy. Enable `configUSE_MUTEXES` priority inheritance as a secondary fix.
- **Expected chart impact:** `response_us` drops from ~80,000 µs (80 ms) to <5,000 µs (<5 ms).

### Optimization 2: Tune Tick Rate
- **Before:** `configTICK_RATE_HZ = 1000`. RTOS tick ISR fires 1000×/second, consuming measurable CPU overhead.
- **Fix:** Lower to `configTICK_RATE_HZ = 500`. All task periods are multiples of 2 ms so correctness is unaffected.
- **Expected chart impact:** `idle` CPU % increases ~2–3 pp; `latency_us` histogram narrows.

### Optimization 3: Right-Size Task Stacks
- **Before:** All stacks provisioned at 512 words (2 KB each) = 10 KB total.
- **Fix:** Use `stack_hwm` data collected in "before" mode to set each stack to `hwm + 20%` safety margin.
- **Expected chart impact:** Total stack RAM drops from 10 KB to ~4–5 KB (shown as bar chart).

---

## 5. Python Visualization

### 5.1 collector.py
- Opens the COM port at 115200 baud
- Parses newline-delimited JSON frames
- Appends rows to `data_before.csv` or `data_after.csv` based on `phase` field
- Runs until Ctrl-C; prints a live summary line per frame

### 5.2 plotter.py
- Reads both CSVs
- Generates and saves 4 charts as PNG:

| Chart | Type | X-axis | Y-axis |
|-------|------|--------|--------|
| CPU Utilization per Task | Grouped bar | Task name | % CPU (before vs after) |
| Context Switch Latency | Histogram overlay | Latency (µs) | Count (before vs after) |
| ControlTask Response Time | Line time-series | Time (s) | Response time (µs) |
| Stack Memory Usage | Bar | Task name | Bytes (allocated vs peak used) |

All charts use a consistent color scheme (blue = before, green = after). Saved to `python/charts/`.

---

## 6. File Structure

```
RTOS_Optimization/
├── firmware/                        ← STM32CubeIDE project root
│   ├── Core/Src/
│   │   ├── tasks/
│   │   │   ├── sensor_task.c
│   │   │   ├── control_task.c
│   │   │   ├── comms_task.c
│   │   │   ├── logger_task.c
│   │   │   └── idle_monitor.c
│   │   ├── metrics.c                ← DWT init + timing helpers
│   │   └── uart_protocol.c          ← JSON serialization
│   └── Core/Inc/
│       ├── tasks/
│       ├── metrics.h
│       └── uart_protocol.h
├── python/
│   ├── collector.py
│   ├── plotter.py
│   └── charts/                      ← generated PNGs land here
└── docs/
    └── superpowers/specs/
        └── 2026-05-21-rtos-optimization-design.md
```

---

## 7. FreeRTOS Configuration Highlights

```c
#define configUSE_PREEMPTION              1
#define configUSE_MUTEXES                 1
#define configUSE_RECURSIVE_MUTEXES       0
#define configGENERATE_RUN_TIME_STATS     1
#define configUSE_TRACE_FACILITY          1
#define configUSE_STATS_FORMATTING_FUNCS  1
#define configTICK_RATE_HZ                1000   // changed to 500 in opt 2
#define configMAX_PRIORITIES              5
#define configMINIMAL_STACK_SIZE          128
#define configTOTAL_HEAP_SIZE             (32 * 1024)
```

Runtime stats timer: TIM2 configured at `configTICK_RATE_HZ × 10` = 10 kHz (before) / 5 kHz (after), providing the time base for `portGET_RUN_TIME_COUNTER_VALUE()`.

---

## 8. Success Criteria

- [ ] All 5 tasks run without stack overflow or heap exhaustion
- [ ] UART stream produces valid JSON at ≥1 Hz with no frame drops
- [ ] `response_us` in "before" mode consistently shows inversion spikes >50 ms
- [ ] All 3 optimizations produce measurable, chart-visible improvement
- [ ] 4 charts generated with before/after comparison, saved as PNG
- [ ] Project compiles and runs from a clean STM32CubeIDE import

---

## 9. Out of Scope

- Real sensor hardware (ADC values are simulated with a counter + noise function)
- Wireless/BLE transmission
- RTOS trace tools (Percepio Tracealyzer, SEGGER SystemView)
- SD card logging
