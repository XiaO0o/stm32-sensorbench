#include <string.h>
#include <zephyr/sys/byteorder.h>
#include <zephyr/sys/crc.h>
#include <zephyr/sys/util.h>

#include "benchmark.h"

void bench_begin(struct benchmark *run, const struct request *req, uint64_t now)
{
	memset(run, 0, sizeof(*run));
	run->request_id = req->id;
	run->start_us = now + WARMUP_US;
	run->delayed = req->opcode == CMD_DELAYED;
	run->active = true;
}

bool bench_in_window(const struct benchmark *run, uint64_t t_us)
{
	return run->active && t_us >= run->start_us && t_us - run->start_us < WINDOW_US;
}

bool bench_sent(struct benchmark *run, uint64_t t_us, bool success)
{
	if (!bench_in_window(run, t_us)) {
		return false;
	}
	if (!success) {
		run->timeouts++;
		return false;
	}
	run->sent++;
	return run->delayed && run->sent % STALL_EVERY == 0;
}

static void finish(uint8_t *out)
{
	sys_put_le16(crc16_itu_t(0xFFFF, out + 2, 44), out + 46);
}

/* Report only after drain. All records echo the experiment ID and boot ID. */
void bench_report(const struct benchmark *run, uint32_t boot, uint64_t stop_us,
		  bool (*send)(const uint8_t *))
{
	uint8_t out[REPLY_SIZE] = {0xA5, 0x5A, 1, 4, 40, 0};

	sys_put_le32(run->request_id, out + 6);
	sys_put_le32(boot, out + 10);
	sys_put_le64(run->start_us, out + 14);
	sys_put_le32(run->reads, out + 22);
	sys_put_le32(run->sent, out + 26);
	sys_put_le32(run->dropped, out + 30);
	sys_put_le32(run->read_errors, out + 34);
	sys_put_le32(run->conversion_errors, out + 38);
	sys_put_le32(run->timeouts, out + 42);
	finish(out);
	send(out);

	out[3] = 5;
	for (uint32_t i = 0; i < MIN(run->count, MAX_STALLS); ++i) {
		const struct stall *event = &run->events[i];

		sys_put_le32((i + 1) * STALL_EVERY, out + 14);
		sys_put_le32(event->seq, out + 18);
		sys_put_le64(event->before_us, out + 22);
		sys_put_le64(event->after_us, out + 30);
		sys_put_le64(0, out + 38);
		finish(out);
		send(out);
	}

	out[3] = 6;
	sys_put_le64(stop_us, out + 14);
	sys_put_le32(run->first_seq, out + 22);
	sys_put_le32(run->peak, out + 26);
	sys_put_le32(run->count, out + 30);
	sys_put_le32(run->delayed ? STALL_MS : 0, out + 34);
	sys_put_le32(STALL_EVERY, out + 38);
	sys_put_le32(WINDOW_US, out + 42);
	finish(out);
	send(out);
}
