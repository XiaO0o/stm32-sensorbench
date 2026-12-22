#include <string.h>
#include <zephyr/sys/byteorder.h>
#include <zephyr/sys/crc.h>
#include <zephyr/ztest.h>

#include "benchmark.h"

static struct benchmark run;
static struct request delayed = {.id = 17, .opcode = CMD_DELAYED};

ZTEST(benchmark, test_half_open_window)
{
	const uint64_t base = UINT32_MAX - 50ULL;

	bench_begin(&run, &delayed, base);
	zassert_equal(run.start_us, base + 5000000ULL);
	zassert_false(bench_in_window(&run, run.start_us - 1));
	zassert_true(bench_in_window(&run, run.start_us));
	zassert_true(bench_in_window(&run, run.start_us + 59999999));
	zassert_false(bench_in_window(&run, run.start_us + 60000000));
}

ZTEST(benchmark, test_sender_cadence)
{
	struct request normal = {.id = 42, .opcode = CMD_NORMAL};

	bench_begin(&run, &delayed, 0);
	for (uint32_t i = 1; i <= 300; i++) {
		zassert_false(bench_sent(&run, WARMUP_US - 1, true));
		zassert_false(bench_sent(&run, WARMUP_US + i, false));
		zassert_equal(bench_sent(&run, WARMUP_US + i, true), i % 100 == 0);
	}
	zassert_false(bench_sent(&run, WARMUP_US + WINDOW_US, true));
	zassert_equal(run.sent, 300);
	zassert_equal(run.timeouts, 300);
	bench_begin(&run, &normal, 0);
	zassert_equal(run.sent, 0);
	zassert_equal(run.timeouts, 0);
	for (int i = 0; i < 200; ++i) {
		zassert_false(bench_sent(&run, WARMUP_US + i, true));
	}
	zassert_equal(run.sent, 200);
}

static int reports;
static bool inspect(const uint8_t *frame)
{
	zassert_equal(frame[3], 4 + reports);
	zassert_equal(sys_get_le32(frame + 6), 17);
	zassert_equal(sys_get_le32(frame + 10), 1234);
	zassert_equal(sys_get_le16(frame + 46), crc16_itu_t(0xffff, frame + 2, 44));
	if (reports == 0) {
		zassert_equal(sys_get_le64(frame + 14), WARMUP_US);
		zassert_equal(sys_get_le32(frame + 26), 100);
	} else if (reports == 1) {
		zassert_equal(sys_get_le32(frame + 14), 100);
		zassert_equal(sys_get_le32(frame + 18), 399);
		zassert_equal(sys_get_le64(frame + 30), 7041000);
	} else {
		zassert_equal(sys_get_le32(frame + 30), 1);
		zassert_equal(sys_get_le32(frame + 34), 40);
		zassert_equal(sys_get_le32(frame + 42), 60000000);
	}
	reports++;
	return true;
}

ZTEST(benchmark, test_post_drain_report)
{
	bench_begin(&run, &delayed, 0);
	run.reads = 100;
	run.sent = 100;
	run.count = 1;
	run.events[0] = (struct stall){399, 7000000, 7041000};
	reports = 0;
	bench_report(&run, 1234, 66000000, inspect);
	zassert_equal(reports, 3);
}

ZTEST(benchmark, test_reject_restart_while_busy)
{
	const struct snapshot stats = {0};
	bool running = false;
	uint8_t reply[REPLY_SIZE];

	control_reply(reply, &delayed, &running, &stats);
	zassert_true(running);
	zassert_equal(reply[11], 0);
	control_reply(reply, &delayed, &running, &stats);
	zassert_true(running);
	zassert_equal(reply[11], 2);
}

static uint8_t footer[REPLY_SIZE];

static bool save_record(const uint8_t *frame)
{
	memcpy(footer, frame, sizeof(footer));
	return true;
}

ZTEST(benchmark, test_stability_profiles)
{
	static const struct {
		uint8_t op, hz, xl, g;
		uint32_t seconds;
	} cases[] = {
		{6, 26, 0x28, 0x24, 600},
		{7, 104, 0x48, 0x44, 600},
		{8, 52, 0x38, 0x34, 1800},
	};
	const uint64_t base = UINT32_MAX - WARMUP_US - 1;

	for (size_t i = 0; i < ARRAY_SIZE(cases); ++i) {
		struct request req = {.opcode = cases[i].op};
		uint64_t end = base + WARMUP_US + cases[i].seconds * 1000000ULL;

		bench_begin(&run, &req, base);
		zassert_equal(run.rate_hz, cases[i].hz);
		zassert_true(bench_in_window(&run, end - 1));
		zassert_false(bench_in_window(&run, end));
		run.sent = 99;
		zassert_false(bench_sent(&run, end - 1, true));
		run.ctrl1_xl = cases[i].xl;
		run.ctrl2_g = cases[i].g;
		zassert_true(bench_rate_matches(run.rate_hz, run.ctrl1_xl, run.ctrl2_g));
		zassert_false(bench_rate_matches(run.rate_hz, run.ctrl1_xl ^ 0x10, run.ctrl2_g));
		zassert_false(bench_rate_matches(run.rate_hz, run.ctrl1_xl, run.ctrl2_g ^ 0x10));
		bench_report(&run, 7, end, save_record);
		zassert_equal(footer[3], 6);
		zassert_equal(sys_get_le16(footer + 38), cases[i].hz);
		zassert_equal(footer[40], cases[i].xl);
		zassert_equal(footer[41], cases[i].g);
		zassert_equal(sys_get_le32(footer + 42), end - run.start_us);
		zassert_equal(sys_get_le16(footer + 46), crc16_itu_t(0xffff, footer + 2, 44));
	}
}

ZTEST(benchmark, test_rate_change_requires_idle_and_verified_settings)
{
	struct snapshot stats = {.queued = true, .rate_error = true};
	bool running = false;
	uint8_t reply[REPLY_SIZE];

	for (uint8_t op = 6; op <= 8; ++op) {
		struct request req = {.opcode = op};

		stats.rate_error = true;
		control_reply(reply, &req, &running, &stats);
		zassert_equal(reply[11], 3);
		zassert_false(running);
		stats.rate_error = false;
		control_reply(reply, &req, &running, &stats);
		zassert_equal(reply[11], 0);
		zassert_true(running);
		control_reply(reply, &req, &running, &stats);
		zassert_equal(reply[11], 2);
		zassert_true(running);
		req.opcode = CMD_STOP;
		control_reply(reply, &req, &running, &stats);
		zassert_false(running);
	}
}

ZTEST_SUITE(benchmark, NULL, NULL, NULL, NULL, NULL);
