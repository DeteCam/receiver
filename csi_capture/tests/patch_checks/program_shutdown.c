// Feeds records to VesperCSI's own code the way the kernel would, stops it like Ctrl-C, and leaves the file it wrote.
// Usage: program_shutdown <output file> <number of records> <subcarriers>
#include <vespercsi/csi.h>
#include <vespercsi/options.h>
#include <vespercsi/signal.h>
#include <fcntl.h>
#include <netlink/genl/genl.h>
#include <signal.h>
#include <stdlib.h>

extern vespercsi_csi_ringbuffer_listpool_t* vespercsi_csi_ringbuffer_capture;
extern vespercsi_csi_ringbuffer_listpool_t* vespercsi_csi_ringbuffer_consume;

static uint32_t subcarriers;

static void feed_one(uint32_t number){
    uint32_t size = 4 * subcarriers * 2;
    vespercsi_csi_header_t header = {.csi_data_size = size, .num_rx = 2, .num_tx = 1, .num_subcarriers = subcarriers,
        .rssi1 = 40, .rssi2 = 50, .src_mac = {2, 0, 0, 0, 0, 1}, .rateNflag = RATE_MCS_HT_MSK};
    static uint8_t data[4 * 1992 * 2] = {1};
    memcpy((uint8_t*)&header + 88, &number, sizeof(number));

    // The same attributes in the same order as cfg80211_vendor_event_alloc_ucast() writes them
    struct nl_msg* msg = nlmsg_alloc_size(size + 1024);
    genlmsg_put(msg, 0, 0, 0, 0, 0, NL80211_CMD_VENDOR, 0);
    nla_put_u32(msg, NL80211_ATTR_WIPHY, 0);
    nla_put_u32(msg, NL80211_ATTR_VENDOR_ID, 0x001735);
    nla_put_u32(msg, NL80211_ATTR_VENDOR_SUBCMD, 0x24);
    struct nlattr* nested = nla_nest_start(msg, NL80211_ATTR_VENDOR_DATA);
    nla_put(msg, IWL_MVM_VENDOR_ATTR_CSI_HDR, sizeof(header), &header);
    nla_put(msg, IWL_MVM_VENDOR_ATTR_CSI_DATA, size, data);
    nla_nest_end(msg, nested);
    vespercsi_csi_capture_handler(msg, NULL);
    nlmsg_free(msg);
}

static void* feed(void* count){
    for(uint32_t i = 0; i < *(uint32_t*)count; i++){
        feed_one(i);
    }
    return NULL;
}

int main(int argc, char* argv[]){
    uint32_t count = atoi(argv[2]);
    subcarriers = atoi(argv[3]);
    vespercsi_options.unrestricted = true;
    vespercsi_options.out_file_set = true;
    strcpy(vespercsi_options.out_file_path, argv[1]);
    vespercsi_signal_init();

    // vespercsi_csi_controller_init() without its search for a Wi-Fi card
    vespercsi_csi_controller_t* controller = &vespercsi_csi_controller;
    controller->netlink.netlink_socket = nl_socket_alloc();
    genl_connect(controller->netlink.netlink_socket);
    controller->netlink.netlink_socket_fd = nl_socket_get_fd(controller->netlink.netlink_socket);
    vespercsi_csi_ringbuffer_listpool_init(&controller->vespercsi_csi_ringbuffer_1);
    vespercsi_csi_ringbuffer_listpool_init(&controller->vespercsi_csi_ringbuffer_2);
    vespercsi_csi_ringbuffer_capture = &controller->vespercsi_csi_ringbuffer_1;
    vespercsi_csi_ringbuffer_consume = &controller->vespercsi_csi_ringbuffer_2;
    controller->vespercsi_csi_out_file = open(argv[1], O_CREAT | O_APPEND | O_WRONLY, 0644);

    // From here on in the order of VesperCSI's main()
    vespercsi_csi_consume_start();
    pthread_create(&controller->runner_capture_thread, NULL, feed, &count);
    pthread_join(controller->runner_capture_thread, NULL);
    pthread_create(&controller->runner_capture_thread, NULL, feed, &(uint32_t){0});
    raise(SIGINT);
    vespercsi_csi_capture_stop();
    vespercsi_csi_consume_stop();
    return 0;
}
