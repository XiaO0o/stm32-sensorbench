#include <string.h>
#include <zephyr/ztest.h>

#include "control.h"

/* Independent Python struct.pack and binascii.crc_hqx vectors. Sync in the ID. */
static const uint8_t start[] = {
	0xa5, 0x5a, 1, 2, 5, 0, 0x78, 0xa5, 0x5a, 0x12, 1, 0xf7, 0xa0
};

ZTEST(control, test_start_and_snapshot)
{
	static const uint8_t expected[] = {
		0xa5, 0x5a, 1, 3, 40, 0, 0x78, 0xa5, 0x5a, 0x12, 1, 0, 1, 1,
		0x78, 0x56, 0x34, 0x12, 15, 0, 0, 0, 6, 0, 0, 0, 2, 0, 0, 0,
		3, 0, 0, 0, 4, 0, 0, 0, 3, 0, 0, 0, 4, 0, 0, 0, 0x5c, 0xc5
	};
	struct request_parser parser = {0};
	struct request request;
	bool running = false;
	uint8_t reply[REPLY_SIZE];
	const struct snapshot stats = {
		.boot_id = 0x12345678, .reads = 15, .sent = 6, .dropped = 2,
		.read_errors = 3, .conversion_errors = 4, .tx_timeouts = 3,
		.peak_depth = 4, .queued = true,
	};

	for (size_t i = 0; i < sizeof(start); i++) {
		zassert_equal(request_feed(&parser, start[i], &request), i == sizeof(start) - 1);
	}
	control_reply(reply, &request, &running, &stats);
	zassert_true(running);
	BUILD_ASSERT(sizeof(expected) == REPLY_SIZE);
	zassert_mem_equal(reply, expected, sizeof(expected));
}

ZTEST(control, test_corruption_and_truncation)
{
	struct request request;
	uint8_t bad[REQUEST_SIZE];

	for (size_t i = 0; i < sizeof(start); i++) {
		struct request_parser parser = {0};

		memcpy(bad, start, sizeof(start));
		bad[i] ^= 1;
		for (size_t j = 0; j < sizeof(bad); j++) {
			zassert_false(request_feed(&parser, bad[j], &request));
		}
		for (size_t j = 0; j < i; j++) {
			zassert_false(request_feed(&parser, start[j], &request));
		}
		for (size_t j = 0; j < sizeof(start); j++) {
			zassert_equal(request_feed(&parser, start[j], &request),
				      j == sizeof(start) - 1);
		}
		zassert_equal(request.id, 0x125aa578);
	}
}

ZTEST(control, test_state_and_repeated_commands)
{
	const uint8_t opcodes[] = {3, 255, 1, 1, 3, 255, 2, 2, 3};
	const bool states[] = {0, 0, 1, 1, 1, 1, 0, 0, 0};
	const struct snapshot stats = {0};
	bool running = false;
	uint8_t reply[REPLY_SIZE];

	for (size_t i = 0; i < sizeof(opcodes); i++) {
		struct request request = {.id = i, .opcode = opcodes[i]};

		control_reply(reply, &request, &running, &stats);
		zassert_equal(reply[10], opcodes[i]);
		zassert_equal(reply[11], opcodes[i] == 255);
		zassert_equal(reply[12], states[i]);
		zassert_equal(running, states[i]);
	}
}

ZTEST_SUITE(control, NULL, NULL, NULL, NULL, NULL);
