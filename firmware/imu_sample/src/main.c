#include <errno.h>
#include <zephyr/drivers/i2c.h>
#include <zephyr/drivers/sensor.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>

#define IMU_NODE DT_INST(0, st_ism330dhcx)
#define CTRL1_XL   0x10
#define CTRL2_G    0x11
#define STATUS_REG 0x1E
#define BOTH_READY (BIT(0) | BIT(1)) /* XLDA and GDA */

BUILD_ASSERT(DT_SAME_NODE(DT_BUS(IMU_NODE), DT_NODELABEL(i2c2)));
BUILD_ASSERT(DT_REG_ADDR(IMU_NODE) == 0x6B);
BUILD_ASSERT(IS_ENABLED(CONFIG_TIMER_HAS_64BIT_CYCLE_COUNTER));

static const struct device *const imu = DEVICE_DT_GET(IMU_NODE);
static const struct i2c_dt_spec bus = I2C_DT_SPEC_GET(IMU_NODE);

struct sample {
	uint64_t time_us;
	struct sensor_value accel[3];
	struct sensor_value gyro[3];
};

static int check_config(void)
{
	uint8_t xl;
	uint8_t g;
	int err = i2c_reg_read_byte_dt(&bus, CTRL1_XL, &xl);

	if (err == 0) {
		err = i2c_reg_read_byte_dt(&bus, CTRL2_G, &g);
	}
	if (err != 0) {
		return err;
	}

	printk("# CTRL1_XL=0x%02X CTRL2_G=0x%02X\n", xl, g);
	/* Check 52 Hz, +/-4 g and +/-500 dps. Ignore the XL filter bits. */
	return ((xl & 0xFC) == 0x38 && g == 0x34) ? 0 : -EINVAL;
}

/* Return 1 for a fresh pair, 0 while waiting, or a negative error. */
static int read_sample(struct sample *s)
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
	/* Timestamp the completed fetch before conversion and serial output. */
	s->time_us = k_cyc_to_us_floor64(k_cycle_get_64());
	err = sensor_channel_get(imu, SENSOR_CHAN_ACCEL_XYZ, s->accel);
	if (err != 0) {
		return err;
	}
	err = sensor_channel_get(imu, SENSOR_CHAN_GYRO_XYZ, s->gyro);
	return err == 0 ? 1 : err;
}

static void print_xyz(const struct sensor_value xyz[3])
{
	for (int i = 0; i < 3; i++) {
		/* Preserve the sign of values between -1 and 0 without floats. */
		int64_t micro = sensor_value_to_micro(&xyz[i]);
		uint32_t magnitude = (uint32_t)(micro < 0 ? -micro : micro);

		printk(",%s%u.%06u", micro < 0 ? "-" : "",
		       magnitude / 1000000U, magnitude % 1000000U);
	}
}

int main(void)
{
	uint32_t seq = 0;
	uint32_t errors = 0;
	int64_t last_report_ms = k_uptime_get();
	struct sample s;

	if (!device_is_ready(imu) || !i2c_is_ready_dt(&bus)) {
		printk("# FAIL: IMU or I2C2 not ready\n");
		return -ENODEV;
	}

	int err = check_config();

	if (err != 0) {
		printk("# FAIL: IMU configuration error %d\n", err);
		return err;
	}

	printk("# ISM330DHCX 52 Hz, accel m/s^2, gyro rad/s\n");
	printk("seq,t_us,ax,ay,az,gx,gy,gz,read_errors\n");
	while (true) {
		int result = read_sample(&s);

		if (result < 0) {
			errors++;
			printk("# read_error=%d total=%u\n", result, errors);
			k_msleep(20);
		} else if (result == 0) {
			if (k_uptime_get() - last_report_ms >= 1000) {
				printk("# waiting for both data-ready flags\n");
				last_report_ms = k_uptime_get();
			}
			k_msleep(1);
		} else {
			uint32_t id = seq++;

			last_report_ms = k_uptime_get();
			printk("%u,%llu", id, (unsigned long long)s.time_us);
			print_xyz(s.accel);
			print_xyz(s.gyro);
			printk(",%u\n", errors);
		}
	}
}
