/*
 * Runs the driver's own code that puts CSI records together (cut out of vendor-cmd.c by test_patches.py) without a card.
 * Input: one notification per word. H = header, i/n = chunk i of n, - = lost on the way.
 * Output: the number of whole records that go to user space, and the number of kernel warnings.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint8_t u8;
typedef uint16_t u16, __le16;
typedef uint32_t u32, __le32;
#define __packed __attribute__((packed))
#define le32_to_cpu(x) (x)
#define le16_get_bits(value, mask) (((value) & (mask)) / ((mask) & -(mask)))
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define BUILD_BUG_ON(condition) _Static_assert(!(condition), #condition)

static int warnings, delivered;
#define WARN_ON(condition) ({ int hit = !!(condition); warnings += hit; hit; })
#define WARN_ON_ONCE(condition) ({ static int seen; int hit = !!(condition); warnings += hit && !seen; seen |= hit; hit; })

/* the firmware interface, as in fw/api/location.h */
#define IWL_CSI_MAX_EXPECTED_CHUNKS		16
#define IWL_CSI_CHUNK_CTL_NUM_MASK_VER_1	0x0003
#define IWL_CSI_CHUNK_CTL_IDX_MASK_VER_1	0x000c
#define IWL_CSI_CHUNK_CTL_NUM_MASK_VER_2	0x00ff
#define IWL_CSI_CHUNK_CTL_IDX_MASK_VER_2	0xff00
struct iwl_csi_chunk_notification {
	__le32 token;
	__le16 seq;
	__le16 ctl;
	__le32 size;
	u8 data[];
} __packed;

/* just enough of the kernel for these functions */
struct page { char memory[64]; };
struct iwl_rx_packet { u32 payload_len; u8 data[]; };
struct iwl_rx_cmd_buffer { struct page *_page; int _offset; u32 _rx_page_order; };
struct iwl_csi_data_buffer { struct page *page; unsigned int offset; unsigned int page_order; };
struct iwl_mvm {
	struct iwl_csi_data_buffer csi_data_entries[IWL_CSI_MAX_EXPECTED_CHUNKS + 1];
	u32 csi_incomplete;
	struct { u8 csi_notif; } cmd_ver;
};
static void *page_address(struct page *page) { return page->memory; }
static void __free_pages(struct page *page, unsigned int order) { (void)order; free(page); }
static void *rxb_addr(struct iwl_rx_cmd_buffer *rxb) { return rxb->_page->memory; }
static u32 iwl_rx_packet_payload_len(const struct iwl_rx_packet *pkt) { return pkt->payload_len; }
static struct page *rxb_steal_page(struct iwl_rx_cmd_buffer *rxb)
{
	struct page *page = rxb->_page;

	rxb->_page = NULL;
	return page;
}

/* every chunk carries its number and their count, so a record is whole if they come out as 1, 2, ... count */
static void iwl_mvm_send_csi_event(struct iwl_mvm *mvm, void *hdr, unsigned int hdr_len, void **data, unsigned int *len)
{
	int i, whole = 1, count = 0;

	(void)mvm, (void)hdr, (void)hdr_len;
	for (i = 0; len[i] && data[i]; i++) {
		whole &= ((u8 *)data[i])[0] == i + 1;
		count = ((u8 *)data[i])[1];
	}
	delivered += whole && i == count;
}

#include "cut_out.c"

int main(int argc, char **argv)
{
	static struct iwl_mvm mvm = { .cmd_ver.csi_notif = 2 };
	int n, chunk, count;

	for (n = 1; n < argc; n++) {
		struct iwl_rx_cmd_buffer rxb = { ._page = calloc(1, sizeof(struct page)) };
		struct iwl_rx_packet *pkt = rxb_addr(&rxb);
		struct iwl_csi_chunk_notification *body = (void *)pkt->data;

		if (!strcmp(argv[n], "H")) {
			pkt->payload_len = 4;
			iwl_mvm_rx_csi_header(&mvm, &rxb);
		} else if (sscanf(argv[n], "%d/%d", &chunk, &count) == 2) {
			body->ctl = (chunk - 1) << 8 | count;
			body->size = 2;
			body->data[0] = chunk;
			body->data[1] = count;
			pkt->payload_len = sizeof(*body) + body->size;
			iwl_mvm_rx_csi_chunk(&mvm, &rxb);
		}
		free(rxb._page);	/* as iwl_free_rxb() does if the page was not stolen */
	}
	iwl_mvm_csi_free_pages(&mvm);
	printf("%d %d\n", delivered, warnings);
	return 0;
}
