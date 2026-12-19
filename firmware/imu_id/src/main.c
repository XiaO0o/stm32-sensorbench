#include <errno.h>
#include <stdint.h>

#include <zephyr/devicetree.h>
#include <zephyr/drivers/i2c.h>
#include <zephyr/sys/printk.h>
#include <zephyr/sys/util.h>

#define IMU_NODE DT_INST(0, st_ism330dhcx)
#define WHO_AM_I_REG 0x0F
#define ISM330DHCX_ID 0x6B

BUILD_ASSERT(DT_SAME_NODE(DT_BUS(IMU_NODE), DT_NODELABEL(i2c2)),
	     "Expected the onboard IMU on I2C2");

/* The bus address comes from the board. The expected ID comes from the datasheet. */
static const struct i2c_dt_spec imu = I2C_DT_SPEC_GET(IMU_NODE);

int main(void)
{
	uint8_t id;
	int err;

	printk("ISM330DHCX I2C2 addr=0x%02X reg=0x%02X\n", imu.addr, WHO_AM_I_REG);
	if (!i2c_is_ready_dt(&imu)) {
		printk("FAIL: I2C2 controller not ready\n");
		return -ENODEV;
	}

	err = i2c_reg_read_byte_dt(&imu, WHO_AM_I_REG, &id);
	if (err != 0) {
		printk("FAIL: WHO_AM_I read error %d\n", err);
		return err;
	}

	printk("WHO_AM_I=0x%02X expected=0x%02X\n", id, ISM330DHCX_ID);
	if (id != ISM330DHCX_ID) {
		printk("FAIL: unexpected IMU identity\n");
		return -ENODEV;
	}

	printk("PASS: ISM330DHCX identity matched\n");
	return 0;
}
