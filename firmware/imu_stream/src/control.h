#ifndef SENSORBENCH_CONTROL_H
#define SENSORBENCH_CONTROL_H

#include <stdbool.h>
#include <stdint.h>

#define REQUEST_SIZE 13
#define REPLY_SIZE 48

enum command {
	CMD_START = 1, CMD_STOP = 2, CMD_STATUS = 3,
	CMD_NORMAL = 4, CMD_DELAYED = 5,
	CMD_RATE_26 = 6, CMD_RATE_104 = 7, CMD_SOAK_52 = 8,
};

struct request {
	uint32_t id;
	uint8_t opcode;
};

struct request_parser {
	uint8_t bytes[REQUEST_SIZE];
	uint8_t used;
};

struct snapshot {
	uint32_t boot_id;
	uint32_t reads;
	uint32_t sent;
	uint32_t dropped;
	uint32_t read_errors;
	uint32_t conversion_errors;
	uint32_t tx_timeouts;
	uint32_t peak_depth;
	bool queued;
#ifdef CONFIG_SENSORBENCH_STABILITY
	bool rate_error;
#endif
};

/* Feed bytes in wire order. Only a complete CRC-valid request returns true. */
bool request_feed(struct request_parser *parser, uint8_t byte, struct request *request);
void control_reply(uint8_t out[REPLY_SIZE], const struct request *request,
		   bool *running, const struct snapshot *stats);

#endif
