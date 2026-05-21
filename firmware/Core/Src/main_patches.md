# main.c USER CODE Patches

After CubeMX generates `Core/Src/main.c`, add the following code to the indicated USER CODE sections.

## USER CODE BEGIN Includes

```c
#include "metrics.h"
#include "shared_state.h"
```

## USER CODE BEGIN 2 (before osKernelStart)

```c
metrics_init();
```

## USER CODE BEGIN 4

```c
void HAL_GPIO_EXTI_Callback(uint16_t GPIO_Pin) {
    if (GPIO_Pin == B1_Pin) {
        g_mode = (g_mode == MODE_BEFORE) ? MODE_AFTER : MODE_BEFORE;
    }
}
```

Note: If `B1_Pin` is not defined in main.h, use `GPIO_PIN_13` instead.
