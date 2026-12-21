#ifndef SENSORBENCH_FRAME_QUEUE_H
#define SENSORBENCH_FRAME_QUEUE_H

#include <zephyr/kernel.h>

#include "frame.h"

#define FRAME_QUEUE_CAPACITY 4

/* Only the producer updates these fields. */
struct frame_queue_stats {
	uint32_t accepted;
	uint32_t dropped;
	uint32_t peak_depth;
};

/* Copy one complete frame or drop the incoming frame without waiting. */
int frame_queue_put(const uint8_t frame[IMU_FRAME_SIZE], volatile struct frame_queue_stats *stats);
int frame_queue_get(uint8_t frame[IMU_FRAME_SIZE], k_timeout_t timeout);
uint32_t frame_queue_depth(void);

#endif
