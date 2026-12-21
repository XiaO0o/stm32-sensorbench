#ifndef SENSORBENCH_FRAME_H
#define SENSORBENCH_FRAME_H

#include <zephyr/drivers/sensor.h>

#define IMU_FRAME_SIZE 48

/* In-memory values only. This structure is never copied to the wire. */
struct imu_sample {
	uint64_t t_us;
	uint32_t seq;
	struct sensor_value axes[6]; /* Acceleration XYZ, then angular velocity XYZ. */
};

/* Discard the output buffer if any axis is out of range. */
int imu_encode(uint8_t frame[IMU_FRAME_SIZE], uint32_t boot_id, const struct imu_sample *sample);

#endif
