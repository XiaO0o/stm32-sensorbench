#include <errno.h>
#include <string.h>
#include <zephyr/sys/byteorder.h>
#include <zephyr/ztest.h>

#include "frame_queue.h"

BUILD_ASSERT(FRAME_QUEUE_CAPACITY == 4 && IMU_FRAME_SIZE == 48);

ZTEST(imu_queue, test_copy_and_slot_reuse)
{
	struct frame_queue_stats stats = {0};
	uint8_t in[IMU_FRAME_SIZE], out[IMU_FRAME_SIZE];

	zassert_equal(frame_queue_get(out, K_NO_WAIT), -ENOMSG);
	for (int i = 0; i < 4; ++i) {
		memset(in, i, sizeof(in));
		zassert_ok(frame_queue_put(in, &stats));
	}
	memset(in, 4, sizeof(in));
	zassert_ok(frame_queue_get(out, K_NO_WAIT));
	uint8_t expected[IMU_FRAME_SIZE] = {0};

	zassert_mem_equal(out, expected, sizeof(out));
	zassert_ok(frame_queue_put(in, &stats));
	for (int i = 1; i <= 4; ++i) {
		memset(expected, i, sizeof(expected));
		zassert_ok(frame_queue_get(out, K_NO_WAIT));
		zassert_mem_equal(out, expected, sizeof(out));
	}
	zassert_equal(stats.accepted, 5);
	zassert_equal(stats.dropped, 0);
	zassert_equal(stats.peak_depth, 4);
}

ZTEST(imu_queue, test_drop_newest_then_resume)
{
	struct frame_queue_stats stats = {0};
	struct imu_sample sample = {0};
	uint8_t frame[IMU_FRAME_SIZE];

	/* Offer two batches without consuming any frame until each batch ends. */
	for (uint32_t base = 0; base < 16; base += 8) {
		for (uint32_t i = 0; i < 8; ++i) {
			sample.seq = base + i;
			zassert_ok(imu_encode(frame, 1, &sample));
			zassert_equal(frame_queue_put(frame, &stats), i < 4 ? 0 : -ENOMSG);
		}
		for (uint32_t i = 0; i < 4; ++i) {
			zassert_ok(frame_queue_get(frame, K_NO_WAIT));
			zassert_equal(sys_get_le32(&frame[10]), base + i);
		}
		zassert_equal(frame_queue_get(frame, K_NO_WAIT), -ENOMSG);
	}
	zassert_equal(stats.peak_depth, 4);
	zassert_equal(stats.accepted, 8);
	zassert_equal(stats.dropped, 8);
	zassert_ok(frame_queue_put(frame, &stats));
	zassert_ok(frame_queue_get(frame, K_NO_WAIT));
	zassert_equal(stats.accepted, 9);
	zassert_equal(stats.dropped, 8);
}

static K_THREAD_STACK_DEFINE(rx_stack, 1024);
static struct k_thread receiver;
static K_SEM_DEFINE(started, 0, 1);
static uint8_t received[IMU_FRAME_SIZE];
static int receive_result;

static void wait_for_frame(void *a, void *b, void *c)
{
	/* This cooperative thread runs through to the blocking get. */
	k_sem_give(&started);
	receive_result = frame_queue_get(received, K_SECONDS(2));
}

ZTEST(imu_queue, test_direct_handoff_to_waiting_receiver)
{
	struct frame_queue_stats stats = {0};
	uint8_t frame[IMU_FRAME_SIZE];

	memset(frame, 0x5A, sizeof(frame));
	k_thread_create(&receiver, rx_stack, K_THREAD_STACK_SIZEOF(rx_stack),
			wait_for_frame, NULL, NULL, NULL, K_PRIO_COOP(1), 0, K_NO_WAIT);
	zassert_ok(k_sem_take(&started, K_SECONDS(1)));
	zassert_ok(frame_queue_put(frame, &stats));
	zassert_ok(k_thread_join(&receiver, K_SECONDS(1)));
	zassert_ok(receive_result);
	zassert_mem_equal(received, frame, sizeof(frame));
	zassert_equal(stats.accepted, 1);
	zassert_equal(stats.peak_depth, 0);
	zassert_equal(stats.dropped, 0);
}

ZTEST_SUITE(imu_queue, NULL, NULL, NULL, NULL, NULL);
