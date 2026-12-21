#ifndef SENSORBENCH_BENCHMARK_H
#define SENSORBENCH_BENCHMARK_H

#include "control.h"

#define WARMUP_US 5000000ULL
#define WINDOW_US 60000000ULL
#define STALL_EVERY 100U
#define STALL_MS 40U
#define MAX_STALLS 40U

struct stall {
	uint32_t seq;
	uint64_t before_us;
	uint64_t after_us;
};

struct benchmark {
	/* Fixed from start until the sender has drained. */
	uint32_t request_id;
	uint64_t start_us;
	bool active;
	bool delayed;

	/* Producer only. */
	uint32_t first_seq;
	uint32_t reads;
	uint32_t dropped;
	uint32_t read_errors;
	uint32_t conversion_errors;
	uint32_t peak;

	/* Sender only. */
	uint32_t sent;
	uint32_t timeouts;
	uint32_t count;
	struct stall events[MAX_STALLS];
};

void bench_begin(struct benchmark *run, const struct request *req, uint64_t now);
bool bench_in_window(const struct benchmark *run, uint64_t t_us);
bool bench_sent(struct benchmark *run, uint64_t t_us, bool success);
void bench_report(const struct benchmark *run, uint32_t boot, uint64_t stop_us,
		  bool (*send)(const uint8_t *));

#endif
