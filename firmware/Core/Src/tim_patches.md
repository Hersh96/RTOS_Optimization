# tim.c and tim.h Patches

## tim.h — USER CODE BEGIN Prototypes

```c
void     vConfigureTimerForRunTimeStats(void);
uint32_t ulGetRunTimeCounterValue(void);
```

## tim.c — USER CODE BEGIN 1 (top of file, after includes)

```c
static volatile uint32_t s_runtime_ticks = 0;

void vConfigureTimerForRunTimeStats(void) {
    s_runtime_ticks = 0;
    HAL_TIM_Base_Start_IT(&htim2);
}

uint32_t ulGetRunTimeCounterValue(void) {
    return s_runtime_ticks;
}
```

## tim.c — USER CODE BEGIN 4 (bottom of file)

```c
void HAL_TIM_PeriodElapsedCallback(HAL_TIM_HandleTypeDef *htim) {
    if (htim->Instance == TIM2) {
        s_runtime_ticks++;
    }
}
```
