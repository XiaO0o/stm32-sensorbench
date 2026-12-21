#include <errno.h>
#include <zephyr/sys/byteorder.h>
#include <zephyr/sys/crc.h>

#include "frame.h"

int imu_encode(uint8_t frame[IMU_FRAME_SIZE], uint32_t boot_id, const struct imu_sample *sample)
{
	frame[0] = 0xA5;
	frame[1] = 0x5A;
	frame[2] = 1; /* Protocol version */
	frame[3] = 1; /* IMU data */
	sys_put_le16(40, &frame[4]);
	sys_put_le32(boot_id, &frame[6]);
	sys_put_le32(sample->seq, &frame[10]);
	sys_put_le64(sample->t_us, &frame[14]);

	for (size_t i = 0; i < ARRAY_SIZE(sample->axes); i++) {
		int64_t micro = sensor_value_to_micro(&sample->axes[i]);

		if (micro < INT32_MIN || micro > INT32_MAX) {
			return -ERANGE;
		}
		sys_put_le32((uint32_t)micro, &frame[22 + 4 * i]);
	}

	/* CRC-16/IBM-3740 covers version through gz, excluding sync and CRC. */
	sys_put_le16(crc16_itu_t(0xFFFF, &frame[2], 44), &frame[46]);
	return 0;
}
