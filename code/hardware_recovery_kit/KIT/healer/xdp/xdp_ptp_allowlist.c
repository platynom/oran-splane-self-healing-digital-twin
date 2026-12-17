/* xdp_ptp_allowlist.c -- XDP program for the healer's ISOLATE action (Ubuntu 22.04 path, no xdp-tools).
 *
 * Drops PTP frames (ethertype 0x88F7, untagged or single 802.1Q tag) whose Ethernet SOURCE address is not
 * in the run's provisioning list; every other frame passes. The list is compiled in from
 * provisioning_<run>.json by build_xdp.py (operator configuration, not a fitted value).
 * Attached ONLY when the healer has decided ISOLATE (detection + persistence + unprovisioned source),
 * with:   ip link set dev <if> xdpgeneric object xdp_ptp_allowlist_<run>.o section xdp
 * Removed: ip link set dev <if> xdpgeneric off
 * Generic XDP runs in __netif_receive_skb_core before packet taps (linux v5.15 net/core/dev.c), so ptp4l's
 * ETH_P_ALL socket does not see dropped frames. Verified on PC3 by gate G1.
 */
#ifdef USERSPACE_TEST
#include <stdint.h>
typedef uint8_t __u8; typedef uint16_t __u16; typedef uint32_t __u32;
#define SEC(x)
#define XDP_DROP 1
#define XDP_PASS 2
struct xdp_md { void *data; void *data_end; };
#else
#include <linux/bpf.h>
#define SEC(NAME) __attribute__((section(NAME), used))
#endif

#include "allowlist.h"   /* defines N_ALLOWED and ALLOWED[N_ALLOWED][6] */

static __attribute__((always_inline)) inline int mac_eq(const __u8 *a, const __u8 *b) {
    return a[0] == b[0] && a[1] == b[1] && a[2] == b[2] && a[3] == b[3] && a[4] == b[4] && a[5] == b[5];
}

SEC("xdp")
int xdp_ptp_allowlist(struct xdp_md *ctx) {
    __u8 *data = (__u8 *)(long)ctx->data;
    __u8 *end = (__u8 *)(long)ctx->data_end;
    if (data + 14 > end) return XDP_PASS;
    __u16 et = ((__u16)data[12] << 8) | data[13];
    if (et == 0x8100) {                       /* single VLAN tag */
        if (data + 18 > end) return XDP_PASS;
        et = ((__u16)data[16] << 8) | data[17];
    }
    if (et != 0x88F7) return XDP_PASS;        /* not PTP: never touched */
    const __u8 *src = data + 6;
#pragma unroll
    for (int i = 0; i < N_ALLOWED; i++)
        if (mac_eq(src, ALLOWED[i])) return XDP_PASS;
    return XDP_DROP;                          /* PTP from an unprovisioned source */
}

#ifndef USERSPACE_TEST
char _license[] SEC("license") = "GPL";
#endif
