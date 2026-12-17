
### **Milestone 2 — Build a Droidspaces-compatible kernel**

On a linux machine, download the official source:

```
mkdir -p ~/work/fp5
cd ~/work/fp5

repo init \
  -u https://gerrit-public.fairphone.software/manifest \
  -b kernel/15/fp5

repo sync --detach --current-branch --no-tags
```

Install the compiler and cross-compilation tools (Ubuntu/Debian):

```
sudo apt update
sudo apt install -y clang llvm lld gcc-aarch64-linux-gnu binutils-aarch64-linux-gnu
sudo apt install flex bison
```

Then:

```
cd kernel/msm-5.4

export ARCH=arm64
export CROSS_COMPILE=aarch64-linux-gnu-

TARGET_BUILD_VARIANT=user \
  scripts/gki/generate_defconfig.sh vendor/fp5-qgki_defconfig

KBUILD_OUTPUT=build \
  make CC=clang LLVM=1 vendor/fp5-qgki_defconfig
```

Try build:

```
KBUILD_OUTPUT=build \
  make CC=clang LLVM=1 -j10
```

The kernel image is generated at:

```
build/arch/arm64/boot/Image
```

Source: [Fairphone kernel build procedure](https://code.fairphone.com/projects/fairphone-5/kernel.html?utm_source=chatgpt.com).


### apply the Droidspaces patch:

The above is Fairphone's documented starting point, not the complete Droidspaces build.

Before building, apply the appropriate GKI patches from the Droidspaces documentation and make the required configuration changes.
