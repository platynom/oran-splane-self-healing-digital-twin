/* xdp_ptp_guard.c -- healer action program v2 (16 Dec 2026, development; not yet hardware-tested).
 * Two independent layers, both driven by operator provisioning (guard_cfg.h), no fitted values:
 *  L1 SOURCE allowlist (as xdp_ptp_allowlist.c): PTP from an unprovisioned Ethernet source -> drop.
 *     Enabled only when the healer decides ISOLATE (GUARD_SRC=1 in the map / build).
 *  L2 CONTENT legality for PTP from ANY source, including provisioned ones (the c2/c3 gap):
 *     - messageType not defined by IEEE 1588-2019 Table 36 -> drop
 *     - Announce with grandmasterPriority1 != 128 (G.8275.1 fixes priority1) -> drop
 *     - Announce with currentUtcOffset != provisioned value, or leap61/leap59 set,
 *       while no leap window is provisioned (LEAP_WINDOW_OPEN=0) -> drop
 *  Per-reason drop counters (BPF array map) let the healer see whether the attack is still active
 *  after isolation (auto-release) - frames dropped in XDP are invisible to its packet socket.
 */
#ifdef USERSPACE_TEST
#include <stdint.h>
typedef uint8_t __u8; typedef uint16_t __u16; typedef uint32_t __u32; typedef uint64_t __u64;
#define SEC(x)
#define XDP_DROP 1
#define XDP_PASS 2
struct xdp_md { void *data; void *data_end; };
static __u64 g_cnt[4];
static inline void count(__u32 i){ g_cnt[i]++; }
__u64 get_count(int i){ return g_cnt[i]; }
void reset_counts(void){ for(int i=0;i<4;i++) g_cnt[i]=0; }
#else
#include <linux/bpf.h>
/* minimal libbpf-compatible definitions (no libbpf-dev needed to build) */
#define SEC(NAME) __attribute__((section(NAME), used))
#define __uint(name, val) int (*name)[val]
#define __type(name, val) typeof(val) *name
static void *(*bpf_map_lookup_elem)(void *map, const void *key) = (void *) 1;
struct { __uint(type, BPF_MAP_TYPE_PERCPU_ARRAY); __uint(max_entries, 4); __type(key, __u32); __type(value, __u64); } guard_cnt SEC(".maps");
static __attribute__((always_inline)) inline void count(__u32 i){ __u64 *v=bpf_map_lookup_elem(&guard_cnt,&i); if(v) (*v)++; }
#endif
#include "guard_cfg.h"  /* N_ALLOWED, ALLOWED[][6], GUARD_SRC, PROV_UTC_OFFSET, LEAP_WINDOW_OPEN */
enum { C_SRC=0, C_MTYPE=1, C_PRIO1=2, C_TIMEPROP=3 };
static __attribute__((always_inline)) inline int mac_eq(const __u8 *a, const __u8 *b) {
    return a[0]==b[0]&&a[1]==b[1]&&a[2]==b[2]&&a[3]==b[3]&&a[4]==b[4]&&a[5]==b[5];
}
SEC("xdp")
int xdp_ptp_guard(struct xdp_md *ctx) {
    __u8 *data=(__u8*)(long)ctx->data, *end=(__u8*)(long)ctx->data_end;
    if (data+14>end) return XDP_PASS;
    __u32 off=14; __u16 et=((__u16)data[12]<<8)|data[13];
    if (et==0x8100) { if (data+18>end) return XDP_PASS; et=((__u16)data[16]<<8)|data[17]; off=18; }
    if (et!=0x88F7) return XDP_PASS;
    if (GUARD_SRC) {
        int ok=0; const __u8 *src=data+6;
#pragma unroll
        for (int i=0;i<N_ALLOWED;i++) if (mac_eq(src,ALLOWED[i])) ok=1;
        if (!ok) { count(C_SRC); return XDP_DROP; }
    }
    __u8 *p=data+off;
    if (p+34>end) return XDP_PASS;
    __u8 mt=p[0]&0x0F;
    if (!(mt<=3 || (mt>=8 && mt<=13))) { count(C_MTYPE); return XDP_DROP; }
    if (mt==0x0B) {
        if (p+64>end) return XDP_PASS;
        if (p[47]!=128) { count(C_PRIO1); return XDP_DROP; }
        __u16 utc=((__u16)p[44]<<8)|p[45]; __u8 fl=p[7];
        if (!LEAP_WINDOW_OPEN && (utc!=PROV_UTC_OFFSET || (fl&0x03))) { count(C_TIMEPROP); return XDP_DROP; }
    }
    return XDP_PASS;
}
#ifndef USERSPACE_TEST
char _license[] SEC("license") = "GPL";
#endif
