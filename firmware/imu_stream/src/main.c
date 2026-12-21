#include <errno.h>
#include <zephyr/drivers/entropy.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/i2c.h>
#include <zephyr/drivers/uart.h>
#include <zephyr/kernel.h>
#include <stm32_ll_usart.h>

#include "frame.h"
#ifdef CONFIG_SENSORBENCH_QUEUED
#include "frame_queue.h"
#endif

#define IMU_NODE DT_INST(0, st_ism330dhcx)
#define UART_NODE DT_NODELABEL(usart1)
#define CTRL1_XL 0x10
#define CTRL2_G 0x11
#define STATUS_REG 0x1E
#define INTERNAL_FREQ_FINE 0x63
#define BOTH_READY (BIT(0) | BIT(1)) /* XLDA and GDA */

BUILD_ASSERT(DT_SAME_NODE(DT_BUS(IMU_NODE), DT_NODELABEL(i2c2)));
BUILD_ASSERT(DT_REG_ADDR(IMU_NODE) == 0x6B);
BUILD_ASSERT(DT_PROP(UART_NODE, current_speed) == 115200);
BUILD_ASSERT(IS_ENABLED(CONFIG_TIMER_HAS_64BIT_CYCLE_COUNTER));
BUILD_ASSERT(!IS_ENABLED(CONFIG_UART_CONSOLE) && !IS_ENABLED(CONFIG_PRINTK));

static const struct device *const imu = DEVICE_DT_GET(IMU_NODE);
static const struct i2c_dt_spec bus = I2C_DT_SPEC_GET(IMU_NODE);
static const struct gpio_dt_spec scl = GPIO_DT_SPEC_GET(DT_BUS(IMU_NODE), scl_gpios);
static const struct gpio_dt_spec sda = GPIO_DT_SPEC_GET(DT_BUS(IMU_NODE), sda_gpios);
static const struct device *const uart = DEVICE_DT_GET(UART_NODE);
static const struct device *const rng = DEVICE_DT_GET(DT_CHOSEN(zephyr_entropy));

/* Inspect over SWD without adding diagnostic bytes to the data stream. */
static volatile struct {
	int32_t init_error;
	int32_t freq_fine_raw; /* 0..255, or -1 if the optional read failed. */
	uint32_t reads;
	uint32_t read_errors;
	uint32_t conversion_errors;
	uint32_t sent;
	uint32_t tx_timeouts;
	uint32_t recovery_attempts;
	int32_t recovery_error;
#ifdef CONFIG_SENSORBENCH_QUEUED
	struct frame_queue_stats queue;
#endif
} stats;

static bool sda_held_low(void)
{
	return gpio_pin_get_dt(&scl) == 1 && gpio_pin_get_dt(&sda) == 0;
}

static int ensure_imu_ready(void)
{
	if (device_is_ready(imu)) {
		return 0;
	}
	/* A controller reset can interrupt a read on this single-controller bus. */
	if (!gpio_is_ready_dt(&scl) || !gpio_is_ready_dt(&sda) || !sda_held_low()) {
		return -ENODEV;
	}
	k_msleep(1);
	if (!sda_held_low()) {
		return -ENODEV;
	}

	stats.recovery_attempts++;
	int err = i2c_recover_bus(bus.bus);

	stats.recovery_error = err;
	return err == 0 ? device_init(imu) : err;
}

static int initialize(uint32_t *boot_id)
{
	uint8_t xl, g, fine;

	if (!i2c_is_ready_dt(&bus) || !device_is_ready(uart) || !device_is_ready(rng)) {
		return -ENODEV;
	}
	int err = ensure_imu_ready();

	if (err != 0) {
		return err;
	}
	err = i2c_reg_read_byte_dt(&bus, CTRL1_XL, &xl);
	if (err == 0) {
		err = i2c_reg_read_byte_dt(&bus, CTRL2_G, &g);
	}
	if (err != 0) {
		return err;
	}
	/* Match the text build's 52 Hz, +/-4 g and +/-500 dps profile. */
	if ((xl & 0xFC) != 0x38 || g != 0x34) {
		return -EINVAL;
	}
	err = i2c_reg_read_byte_dt(&bus, INTERNAL_FREQ_FINE, &fine);
	stats.freq_fine_raw = (err == 0) ? fine : -1;
	return entropy_get_entropy(rng, (uint8_t *)boot_id, sizeof(*boot_id));
}

/* Return 1 for a fresh pair, 0 while waiting, or a negative error. */
static int read_sample(struct imu_sample *sample)
{
	uint8_t status;
	int err = i2c_reg_read_byte_dt(&bus, STATUS_REG, &status);

	if (err != 0) {
		return err;
	}
	if ((status & BOTH_READY) != BOTH_READY) {
		return 0;
	}
	err = sensor_sample_fetch(imu);
	if (err != 0) {
		return err;
	}
	sample->t_us = k_cyc_to_us_floor64(k_cycle_get_64());
	err = sensor_channel_get(imu, SENSOR_CHAN_ACCEL_XYZ, &sample->axes[0]);
	if (err != 0) {
		return err;
	}
	err = sensor_channel_get(imu, SENSOR_CHAN_GYRO_XYZ, &sample->axes[3]);
	return err == 0 ? 1 : err;
}

static void send_frame(const uint8_t frame[IMU_FRAME_SIZE])
{
	USART_TypeDef *const port = (USART_TypeDef *)DT_REG_ADDR(UART_NODE);

	for (size_t i = 0; i < IMU_FRAME_SIZE; i++) {
		uart_poll_out(uart, frame[i]);
	}
	/* TXE permits another write. TC also covers the final stop bit. */
	if (WAIT_FOR(LL_USART_IsActiveFlag_TC(port), 5000U, k_busy_wait(1))) {
		stats.sent++;
	} else {
		stats.tx_timeouts++;
	}
}

#ifdef CONFIG_SENSORBENCH_QUEUED
#define SENDER_PRIORITY 1
BUILD_ASSERT(CONFIG_MAIN_THREAD_PRIORITY == 0 && IS_ENABLED(CONFIG_PREEMPT_ENABLED));
BUILD_ASSERT(!IS_ENABLED(CONFIG_SMP));
BUILD_ASSERT(CONFIG_NUM_PREEMPT_PRIORITIES > SENDER_PRIORITY);

#ifdef CONFIG_SENSORBENCH_QUEUE_STRESS
/* Test only. Allow four dequeues after every eight enqueue attempts. */
K_SEM_DEFINE(drain_batch, 0, 1);
#endif

static void sender(void *arg1, void *arg2, void *arg3)
{
	uint8_t frame[IMU_FRAME_SIZE];

	while (true) {
#ifdef CONFIG_SENSORBENCH_QUEUE_STRESS
		if ((stats.sent + stats.tx_timeouts) % FRAME_QUEUE_CAPACITY == 0) {
			k_sem_take(&drain_batch, K_FOREVER);
		}
#endif
		if (frame_queue_get(frame, K_FOREVER) == 0) {
			send_frame(frame);
		}
	}
}

K_THREAD_DEFINE(uart_sender, 1024, sender, NULL, NULL, NULL, SENDER_PRIORITY, 0, 0);
#endif

int main(void)
{
	uint32_t boot_id;
	struct imu_sample sample;
	uint8_t frame[IMU_FRAME_SIZE];
	int err = initialize(&boot_id);

	if (err != 0) {
		stats.init_error = err;
		return err;
	}
	while (true) {
		int result = read_sample(&sample);

		if (result < 0) {
			stats.read_errors++;
			k_msleep(20);
			continue;
		}
		if (result == 0) {
			k_msleep(1);
			continue;
		}
		/* Never reuse a number after a conversion error, drop or timeout. */
		sample.seq = stats.reads++;
		if (imu_encode(frame, boot_id, &sample) != 0) {
			stats.conversion_errors++;
			continue;
		}
#ifdef CONFIG_SENSORBENCH_QUEUED
		frame_queue_put(frame, &stats.queue);
#ifdef CONFIG_SENSORBENCH_QUEUE_STRESS
		if ((stats.queue.accepted + stats.queue.dropped) % (2 * FRAME_QUEUE_CAPACITY) == 0) {
			k_sem_give(&drain_batch);
		}
#endif
#else
		send_frame(frame);
#endif
	}
}
