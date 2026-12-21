#include <errno.h>
#include <zephyr/sys/byteorder.h>
#include <zephyr/ztest.h>

#include "frame.h"

static const uint8_t golden[] = {
#include "golden.inc"
};

BUILD_ASSERT(sizeof(golden) == IMU_FRAME_SIZE);

ZTEST(imu_frame, test_uart_v1_golden_bytes)
{
	const struct imu_sample sample = {
		.t_us = 4295967296ULL,
		.seq = 42,
		.axes = {{0, 125000}, {0, -250000}, {9, 806650},
			 {0, -1}, {0, 500000}, {-1, -250000}},
	};
	uint8_t frame[IMU_FRAME_SIZE];

	zassert_ok(imu_encode(frame, 0x12345678, &sample));
	zassert_mem_equal(frame, golden, sizeof(golden));
}

ZTEST(imu_frame, test_field_limits)
{
	struct imu_sample sample = {
		.t_us = UINT64_MAX,
		.seq = UINT32_MAX,
		.axes = {{-2147, -483648}, {2147, 483647}},
	};
	uint8_t frame[IMU_FRAME_SIZE];

	zassert_ok(imu_encode(frame, 0, &sample));
	zassert_equal(sys_get_le32(&frame[10]), UINT32_MAX);
	zassert_equal(sys_get_le64(&frame[14]), UINT64_MAX);
	zassert_equal(sys_get_le32(&frame[22]), 0x80000000U);
	zassert_equal(sys_get_le32(&frame[26]), 0x7FFFFFFFU);
}

ZTEST(imu_frame, test_reject_axis_overflow)
{
	struct imu_sample sample = {0};
	uint8_t frame[IMU_FRAME_SIZE];

	sample.axes[5] = (struct sensor_value){2147, 483648};
	zassert_equal(imu_encode(frame, 0, &sample), -ERANGE);
	sample.axes[5] = (struct sensor_value){-2147, -483649};
	zassert_equal(imu_encode(frame, 0, &sample), -ERANGE);
}

ZTEST_SUITE(imu_frame, NULL, NULL, NULL, NULL, NULL);
