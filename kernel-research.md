# FP5 kernel research

Date: 2026-12-17. Everything below was verified against the local checkouts, the
factory `boot.img`, and the Fairphone gerrit (`git ls-remote` + fetching the
missing branch).

## 1. Artifacts and tooling

- Factory boot image (as shipped on the phone): [factory/images/boot.img](factory/images/boot.img)
- Inspection/repack tool: [boot-repac.py](boot-repac.py)

```bash
./boot-repac.py factory/images/boot.img                 # inspect
./boot-repac.py factory/images/boot.img -i IMAGE        # repack, writes repac.img
```

The tool parses boot image header v3, extracts the kernel and embedded
`IKCFG_ST` config, decodes the release string (`CONFIG_LOCALVERSION_AUTO=y`
bakes the git commit into `UTS_RELEASE`), and reports the vermagic.

## 2. The installed factory kernel

From the binary itself:

| Field | Value |
|---|---|
| boot header | v3, kernel 43,465,216 B, ramdisk 12,756,395 B |
| os version / patch level | 11.0.0 / 2026-11 (matches FP5.VT34.C.120, Nov 2026) |
| cmdline | empty (board cmdline lives in `vendor_boot.img`) |
| file size | 100,663,296 B = the full 96 MiB `boot` partition, with AVB footer |
| kernel release | `5.4.274-qgki-g3a56af4d923a` |
| kernel commit | `3a56af4d923a` |
| built | Thu Oct 29 18:07:49 CST 2026, `android-new@T2M-NB-BY151` |
| compiler | Android clang 11.0.2 based on `r383902b1` |
| vermagic | `5.4.274-qgki-g3a56af4d923a SMP preempt mod_unload modversions aarch64` |
| config | 6834 lines, `IKCONFIG=y`, `BUILD_ARM64_UNCOMPRESSED_KERNEL=y` |
| LTO/CFI | `LTO=y`, `THINLTO=y`, `LTO_CLANG=y`, `CFI_CLANG=y` |

The AVB footer means the factory image is signed/padded by the Android build;
any image we repack is unsigned.

## 3. Source tree landscape

All kernel variants come from the same gerrit repo
(`gerrit-public.fairphone.software/kernel/msm-5.4`), on different branches:

| Tree / manifest | kernel/msm-5.4 branch | Tip | Notes |
|---|---|---|---|
| standalone kernel manifest (`-b kernel/15/fp5`) | `refs/heads/kernel/15/fp5` | `fd82e4bd0558` | what was built locally at `~/src/fp5/kernel/kernel/msm-5.4` |
| target manifest, public-build (used for `~/src/fp5/target`) | `refs/heads/odm/public-build/target/15/fp5` | `63874b20afd0` | also pins `kernel/build` to the same branch; devicetree pinned to `kernel/15/fp5` |
| target manifest, public | default `refs/heads/odm/rc/target/15/fp5` | `d51836b0c13b` | 2 commits ahead of public-build, 2025-08 level |
| factory boot.img | unknown | `3a56af4d923a` | **not present on any public ref** |

`3a56af4d923a` was checked against all public refs of `kernel/msm-5.4`
(`kernel/15/fp5`, `odm/public-build/target/15/fp5`, `odm/rc/target/15/fp5`);
it is not there. The phone runs a kernel from an unpublished/internal branch,
so the public trees cannot reproduce the installed firmware bit-for-bit.

### Divergence between the two local trees

Common ancestor: `67a8c76d3b27`.

Standalone `kernel/15/fp5` has three commits the target tree lacks:

- `52bcdb200ddb` treewide: resolve compilation error
- `5794a182341b` drivers: staging: add dummy wlan-qc
- `fd82e4bd0558` fp5_QGKI: enable wifi driver (adds `CONFIG_QCA_CLD_WLAN=y`,
  `CONFIG_CNSS_QCA6750=y`)

Target `odm/public-build/target/15/fp5` has one commit the standalone tree
lacks:

- `63874b20afd0` FROMLIST: Makefile: add `-fuse-ld=lld` to
  `KBUILD_HOSTLDFLAGS` when `LLVM=1`

Subprojects:

- same: `techpack/audio`, `techpack/dataipa`, `techpack/video`,
  `arch/arm64/boot/dts/vendor`
- standalone only: `techpack/datarmnet`, `techpack/datarmnet-ext`,
  `drivers/staging/wlan-qc/*`
- different tips: `techpack/display` (`e9fee65` vs `7afa380`),
  `techpack/camera` (`074e222` vs `09a0c98`) — standalone has one extra
  compile-fix commit on each

Config fragments: `fp5_GKI.config` identical; `fp5_QGKI.config` differs only
by the two WLAN lines above. `vendor/fp5-qgki_defconfig` is generated at build
time by `scripts/gki/generate_defconfig.sh` and is not checked in.

## 4. `public` vs `public-build` manifests

Both are branches of the **manifest repo**, not of the kernel:

- `odm/public/15/fp5` → tip `04291db` "FP5: Add Android 15 manifests for
  publication"
- `odm/public-build/15/fp5` → tip `cc7f8b4`, 4 commits on top of `04291db`

The extra public-build commits:

- pin `kernel/msm-5.4` and `kernel/build` to
  `refs/heads/odm/public-build/target/15/fp5`
- add the devicetree subproject (`kernel/msm-extra/devicetree` @ `kernel/15/fp5`)
- add `prebuilts/module_sdk/*` and pin several build-related projects to
  `public-build` branches
- drop some QTI BT/location projects

So `public` is the initial publication snapshot and `public-build` is the
follow-up that makes the published tree buildable. Neither contains the
2026-11 factory kernel commit: `public` resolves the kernel to
`odm/rc/target/15/fp5` (`d51836b0c13b`, 2025-08 level), which was fetched and
checked — `3a56af4d923a` is absent there too.

QSSI (`qssi.xml`, both manifest branches) contains **no** `kernel/msm-5.4`
project — only `kernel/configs`, `kernel/prebuilts/*`, `kernel/tests` and
unrelated reference kernels. The FP5 kernel source exists only in `target.xml`
and the standalone kernel manifest.

## 5. Factory config vs locally built kernel

Local build (standalone tree, plain `make CC=clang LLVM=1` with Ubuntu clang
18.1.3): `5.4.274-qgki-gfd82e4bd0558`, `LTO_NONE=y`, 6871 config lines,
42,095,104-byte `Image`.

Exactly 50 config symbols differ from the factory kernel, all explained by two
causes:

1. **Compiler / LTO (19 symbols)** — factory was built with Android clang 11
   (`r383902b1`) and has `LTO_CLANG/THINLTO/CFI_CLANG`; the local build used
   Ubuntu clang 18 and ended up with `LTO_NONE`. The base
   `arch/arm64/configs/gki_defconfig` does enable `LTO_CLANG`/`CFI_CLANG`, but
   the defconfig-generation step ran without `LLVM=1`, so `LD` defaulted to
   GNU `aarch64-linux-gnu-ld`, `CONFIG_LD_IS_LLD` evaluated false, and
   `LTO_CLANG` (which depends on it) was dropped from the generated
   `vendor/fp5-qgki_defconfig`; the later `make CC=clang LLVM=1` build then
   kept `LTO_NONE`.
2. **WLAN (31 symbols)** — the standalone tree's wifi commits add
   `CONFIG_QCA_CLD_WLAN=y`, `CONFIG_CNSS_QCA6750=y` and the whole `QCACLD`
   option block; the factory config has no `QCA_CLD_WLAN` symbol and
   `# CONFIG_CNSS_QCA6750 is not set`.

Implication: even after aligning source revisions, a local build is not
binary-identical unless it uses the target build flow
([device/qcom/kernelscripts/buildkernel.sh](/home/warits/src/fp5/target/device/qcom/kernelscripts/buildkernel.sh))
with the Android prebuilt clang (`target/prebuilts/clang/host/linux-x86/clang-r383902b1`).

## 6. Repacking `boot.img`

Layout for this device (header v3, `BUILDING_VENDOR_BOOT_IMAGE`):

- `boot.img` = 4096-byte header + kernel (padded) + generic ramdisk (padded);
  no DTB, no cmdline
- `vendor_boot.img` = vendor ramdisk + DTB + board cmdline (must stay stock
  unless modules/DTB are rebuilt)

`./boot-repac.py factory/images/boot.img -i .../build/arch/arm64/boot/Image`
succeeded:

- output `repac.img` = 54,861,824 B (fits the 96 MiB partition)
- ramdisk byte-identical to factory; cmdline, os_version and patch level
  preserved
- AVB footer dropped (image is unsigned)

Flashing notes:

- FP5 is A/B; check `fastboot getvar current-slot`
- unlocked bootloader normally accepts the unsigned image; otherwise flash
  `vbmeta` with `--disable-verity --disable-verification`
- **modules are the real blocker**: vermagic includes the git hash, so a
  kernel built as `...-gfd82e4bd0558` will not load the stock
  `...-g3a56af4d923a` vendor modules, even with a perfectly ABI-stable config.
  To keep stock modules, force the release suffix to match
  (`CONFIG_LOCALVERSION_AUTO=n` +
  `CONFIG_LOCALVERSION="-qgki-g3a56af4d923a"`). Symbol CRCs may still differ
  because the public source is older than the installed firmware — test with
  `fastboot boot` before flashing.

## 7. Droidspaces requirements vs the factory kernel

Checked against the config embedded in the factory `boot.img`.

Missing must-haves (containers cannot start / core features dead):

| Option | Factory | Effect |
|---|---|---|
| `CONFIG_PID_NS` | n | no PID namespaces |
| `CONFIG_SYSVIPC` | n | no SysV IPC |
| `CONFIG_POSIX_MQUEUE` | n | no POSIX message queues |
| `CONFIG_IPC_NS` | absent (depends on the two above) | no IPC namespaces |
| `CONFIG_DEVTMPFS` | n | hardware-access mode gets a plain `/dev` |
| `CONFIG_NETFILTER_XT_MATCH_ADDRTYPE` | n | required for enhanced NAT |

Missing optional/recommended: `USER_NS`, IPv6 NAT
(`IP6_NF_NAT`/`IP6_NF_TARGET_MASQUERADE`), `MACVLAN`,
`TMPFS_POSIX_ACL`/`TMPFS_XATTR`, most UFW/Fail2ban options (`IP_SET*`,
`XT_SET`, `XT_MATCH_RECENT`, `XT_TARGET_LOG`), `BRIDGE_NETFILTER`.
`CFS_BANDWIDTH`/`CGROUP_PIDS` are off by design on GKI (they break the kABI;
the Droidspaces doc says leave them off unless every module is rebuilt and
reflashed together).

Already present: `NAMESPACES`, `UTS_NS`, `NET_NS`, seccomp + filter, cgroups
(`MEMCG`, `MEMCG_SWAP` + `MEMCG_SWAP_ENABLED`, `CPUSETS`), `VETH`, `BRIDGE`,
IPv4 NAT core, `OVERLAY_FS`, loop/ext4, FUSE, TUN.

So the stock kernel is **not** sufficient; patching plus config changes are
required. The locally built Image has exactly the same gaps — it was generated
from the same family of defconfig.

## 8. Droidspaces GKI patches

Relevant patches (all present under
`Documentation/resources/kernel-patches/GKI/below-kernel-6.12/` in the
Droidspaces-OSS checkout):

- `001.GKI-below-6.12-fix_sysvipc_kabi_6_7_8.patch` (primary)
- alternatives: `..._3_4_5.patch`, `..._1_2_3.patch`
- `002.5.10_or_lower_use_android_abi_padding_for_posix_mqueue.patch`

What they do: they do not implement namespaces (5.4 already has the code);
they make the ABI-shifting options safe to enable next to prebuilt vendor
modules.

- **001** moves `task_struct.sysvsem` (fits one u64 reserve) and
  `task_struct.sysvshm` (takes two) out of the middle of the struct into the
  `ANDROID_KABI_RESERVE(n)` padding at the tail, so `CONFIG_SYSVIPC=y` does
  not move any field or `CONFIG_MODVERSIONS` CRC. The three variants differ
  only in which reserve triplet is used: 1-2-3, 3-4-5, or 6-7-8.
- **002** does the same for `user_struct.mq_bytes` → reserve 1, so
  `CONFIG_POSIX_MQUEUE=y` does not grow/shift `user_struct`.

Dry-run against both local msm-5.4 trees:

- all three 001 variants apply (with offset/fuzz; content matches)
- 002 fails one hunk: our 5.4 `user_struct` has only
  `ANDROID_KABI_RESERVE(1/2)` and no `ANDROID_OEM_DATA_ARRAY` macro. Adapt by
  dropping the two `ANDROID_OEM_DATA_ARRAY(1, 2);` lines the patch adds:
  ```c
  #if defined(CONFIG_POSIX_MQUEUE)
      ANDROID_KABI_USE(1, unsigned long mq_bytes);
      ANDROID_KABI_RESERVE(2);
  #else
      ANDROID_KABI_RESERVE(1);
      ANDROID_KABI_RESERVE(2);
  #endif
  ```

All three 001 alternatives are viable on our trees: `task_struct` reserve
slots 1–8 are unused in both checkouts. Follow the doc's order (`6_7_8`
first, then `3_4_5`, then `1_2_3`) only as an empirical fallback in case the
unpublished factory kernel already burned specific slots.

Config side: edit the base `arch/arm64/configs/gki_defconfig` per the
Droidspaces doc, then **rerun `scripts/gki/generate_defconfig.sh`** so the
options flow into the generated `vendor/fp5-qgki_defconfig` (editing the
generated file directly also works, but is overwritten by regeneration). Add
the must list (`SYSVIPC`, `POSIX_MQUEUE`, `IPC_NS`, `PID_NS`, `DEVTMPFS`,
`NETFILTER_XT_MATCH_ADDRTYPE`) plus whichever optional items are wanted
(`USER_NS`, IPv6 NAT, `MACVLAN`, UFW/Fail2ban, tmpfs ACL/xattr). Leave
`CFS_BANDWIDTH` and `CGROUP_PIDS` off.

## 9. Open risks / next steps

1. **No matching source for the installed firmware.** `3a56af4d923a` is not
   public; the public trees are 2025-era. Ask Fairphone for the VT34 source
   drop or wait for publication.
2. **Module compatibility.** Even with the kABI patches and a forced matching
   localversion, symbol CRCs may differ due to source drift. `fastboot boot`
   is the safe test path.
3. **Rebuild path (alternative to kABI patches).** The target Android tree
   builds all modules from source, so the options could be enabled without the
   padding patches if `boot`, `vendor_boot`, `vendor_dlkm` and `system_dlkm`
   are all rebuilt and flashed together — but that requires a source tree
   matching the installed firmware, which we do not have.
4. **LTO/CFI.** To mirror the factory config, generate the defconfig with the
   Android prebuilt clang (`r383902b1`) and `LLVM=1` so `LTO_CLANG/CFI_CLANG`
   survive, or use the full target build flow.
