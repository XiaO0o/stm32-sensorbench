#include <string.h>
#include <zephyr/sys/byteorder.h>
#include <zephyr/sys/crc.h>

#include "control.h"

bool request_feed(struct request_parser *parser, uint8_t byte, struct request *request)
{
	static const uint8_t header[] = {0xA5, 0x5A, 1, 2, 5, 0};
	uint8_t *p = parser->bytes;

	p[parser->used++] = byte;
	if (parser->used < REQUEST_SIZE) {
		return false;
	}
	if (memcmp(p, header, sizeof(header)) != 0 ||
	    crc16_itu_t(0xFFFF, p + 2, 9) != sys_get_le16(p + 11)) {
		/* A truncated request may already contain the next sync. */
		memmove(p, p + 1, --parser->used);
		return false;
	}
	request->id = sys_get_le32(p + 6);
	request->opcode = p[10];
	parser->used = 0;
	return true;
}

void control_reply(uint8_t out[REPLY_SIZE], const struct request *request,
		   bool *running, const struct snapshot *stats)
{
	uint8_t result = 0;

	switch (request->opcode) {
#ifdef CONFIG_SENSORBENCH_BENCHMARK
#ifdef CONFIG_SENSORBENCH_STABILITY
	case CMD_RATE_26:
	case CMD_RATE_104:
	case CMD_SOAK_52:
#endif
	case CMD_NORMAL:
	case CMD_DELAYED:
		if (*running) {
			result = 2;
			break;
		}
		__fallthrough;
#endif
	case CMD_START:
#ifdef CONFIG_SENSORBENCH_STABILITY
		if (stats->rate_error) {
			result = 3;
			break;
		}
#endif
		*running = true;
		break;
	case CMD_STOP:
		*running = false;
		break;
	case CMD_STATUS:
		break;
	default:
		result = 1;
		break;
	}

	out[0] = 0xA5;
	out[1] = 0x5A;
	out[2] = 1;
	out[3] = 3;
	sys_put_le16(40, out + 4);
	sys_put_le32(request->id, out + 6);
	out[10] = request->opcode;
	out[11] = result;
	out[12] = *running;
	out[13] = stats->queued;
	sys_put_le32(stats->boot_id, out + 14);
	sys_put_le32(stats->reads, out + 18);
	sys_put_le32(stats->sent, out + 22);
	sys_put_le32(stats->dropped, out + 26);
	sys_put_le32(stats->read_errors, out + 30);
	sys_put_le32(stats->conversion_errors, out + 34);
	sys_put_le32(stats->tx_timeouts, out + 38);
	sys_put_le32(stats->peak_depth, out + 42);
	sys_put_le16(crc16_itu_t(0xFFFF, out + 2, 44), out + 46);
}
