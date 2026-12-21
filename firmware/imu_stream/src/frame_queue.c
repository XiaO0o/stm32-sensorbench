#include <errno.h>

#include "frame_queue.h"

K_MSGQ_DEFINE(tx_queue, IMU_FRAME_SIZE, FRAME_QUEUE_CAPACITY, 1);

int frame_queue_put(const uint8_t frame[IMU_FRAME_SIZE], volatile struct frame_queue_stats *stats)
{
	int err = k_msgq_put(&tx_queue, frame, K_NO_WAIT);

	if (err == -ENOMSG) {
		stats->dropped++;
	} else if (err == 0) {
		/* On this single core the lower-priority sender cannot preempt us.
		 * Direct delivery to a waiting sender uses no queue slot.
		 */
		uint32_t depth = k_msgq_num_used_get(&tx_queue);

		stats->accepted++;
		if (depth > stats->peak_depth) {
			stats->peak_depth = depth;
		}
	}
	return err;
}

int frame_queue_get(uint8_t frame[IMU_FRAME_SIZE], k_timeout_t timeout)
{
	return k_msgq_get(&tx_queue, frame, timeout);
}
