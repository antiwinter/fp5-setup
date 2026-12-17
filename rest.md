# **Recommended architecture: Fairphone 5 + Android + Droidspaces + Ubuntu Server**



Recommended

&#x20;This is the architecture I'd pursue for your requirements.



Your requirements go beyond running a few Linux applications. You want something approaching a small ARM64 Linux server, including:

- SSH and normal remote administration.
- systemd-managed services.
- Web server and databases.
- Docker / Docker Compose.
- Network namespaces, routing, firewall and WireGuard.
- Direct access to selected hardware devices.
- Persistent services that start automatically after reboot, without opening an app.

**Droidspaces is currently the most promising solution for this combination.** It runs real Linux containers on Android's kernel, with systemd as PID 1, rather than emulating Linux or translating system calls like PRoot.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.droidspaces.org\&sz=32)

Droidspaces Docs+1



There is, however, one important engineering issue: the Fairphone 5 uses a Qualcomm QCM6490 platform and its published Android 15 kernel source is based on Linux 5.4. This is old enough that some modern container features need special attention.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://code.fairphone.com\&sz=32)

Fairphone Open Source+1



I would make kernel compatibility the first milestone, not install Ubuntu and discover the limitations afterwards.

## **1. Target architecture**

**Fairphone 5 hardware**

QCM6490 · ARM64 · 8 GB RAM · 256 GB storage (depending on variant)

**Android 15 / LineageOS**

Android HAL · Wi-Fi · Bluetooth · USB · modem · device drivers

Root: KernelSU preferred

**Droidspaces runtime**

PID / mount / network namespaces · cgroups · veth · container lifecycle

Boot daemon · persistent containers

**Ubuntu Server 24.04 ARM64**

systemd · apt · journald · SSH

&#x20;**Web**

nginx / Caddy

&#x20;**Database**

PostgreSQL / Redis

&#x20;**Containers**

Docker / Compose

&#x20;**Networking**

WireGuard / nftables

**Hardware access**

USB · serial · sensors · selected /dev nodes · GPU where supported

One design decision: keep Android as the hardware/driver host, and Ubuntu as the service-management environment. Don't try to make Ubuntu replace Android's hardware stack.

## **2. The critical part: kernel compatibility**

This is where I would spend the most engineering effort.

The Fairphone 5 kernel source documentation provides:

- Android 15 branch: `kernel/15/fp5`
- Kernel source directory: `kernel/msm-5.4`
- GKI configuration: `vendor/fp5-qgki_defconfig`

Source: [Fairphone 5 kernel build instructions](https://code.fairphone.com/projects/fairphone-5/kernel.html?utm_source=chatgpt.com).

Droidspaces has a separate configuration procedure for GKI kernels. Its requirements are not simply a matter of enabling a few options: some changes can break the kernel ABI and cause proprietary vendor modules to stop loading.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.droidspaces.org\&sz=32)

Droidspaces Docs



### **Required kernel features**

I'd use this checklist as the acceptance criteria.

| Feature                | Why it matters                         | Priority          |
| ---------------------- | -------------------------------------- | ----------------- |
| PID / IPC namespaces   | Container isolation                    | Mandatory         |
| Mount / UTS namespaces | Independent Linux environment          | Mandatory         |
| Seccomp                | Container security                     | Mandatory         |
| Cgroups v2             | systemd and Docker resource management | Mandatory         |
| devtmpfs               | Hardware device visibility             | Mandatory         |
| Network namespaces     | Container networking                   | Mandatory         |
| VETH / bridge          | Container network interfaces           | Mandatory for NAT |
| Netfilter / NAT        | Port forwarding and firewall           | Important         |
| OverlayFS              | Docker storage driver                  | Important         |
| TUN                    | WireGuard / VPN                        | Important         |
| USER_NS                | Docker and sandboxing                  | Recommended       |
| Loop / ext4            | Sparse rootfs images                   | Recommended       |

The Droidspaces GKI guide is particularly important here:

[Droidspaces kernel configuration reference](https://www.droidspaces.org/docs/kernel-configuration.html?utm_source=chatgpt.com)

For the FP5's 5.4 kernel, the guide calls for the GKI ABI-preserving patches, including the SYSVIPC and POSIX message queue patches. Don't blindly copy the non-GKI configuration fragment into the FP5 defconfig.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.droidspaces.org\&sz=32)

Droidspaces Docs



### **My kernel strategy**

I would proceed in this order:

1. Keep the original Fairphone OS initially.
2. Unlock the bootloader.
3. Obtain the exact kernel source corresponding to the installed firmware.
4. Build a kernel with Droidspaces' GKI-compatible patches.
5. Integrate root access using a method compatible with that exact kernel.
6. Preserve the original vendor modules and their ABI.
7. Boot-test the modified kernel before installing any Linux container.

I would initially use Magisk as the practical root option, since Droidspaces explicitly supports it. KernelSU is also supported, but its integration with this particular 5.4 GKI configuration needs verification. Use Droidspaces Daemon Mode for reliable background operation.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.droidspaces.org\&sz=32)

Droidspaces Docs+1



**Important:** Do not flash an arbitrary prebuilt kernel from another device or Android firmware revision. A kernel that boots but cannot load the FP5's vendor modules is not a successful build.

## **3. Installation plan**

I'd divide the implementation into five milestones. Don't proceed to the next one until the previous one passes.

### **Milestone 1 — Prepare the phone**

No Linux container yet

First, establish a recoverable baseline.

On the phone:

- Update to a known-good Fairphone OS firmware.
- Enable developer options and OEM unlocking.
- Unlock the bootloader.
- Verify fastboot and ADB connectivity.
- Obtain the exact firmware build and kernel version.
- Save the original boot-related images and firmware package.

On your Ubuntu workstation:

```
sudo apt install android-tools-adb android-tools-fastboot
```

Check connectivity:

```
adb devices
adb reboot bootloader
fastboot devices
fastboot getvar current-slot
fastboot getvar unlocked
```

The last two commands are useful for understanding the boot configuration; availability of individual fastboot variables can vary.

Keep a copy of the original firmware and a documented recovery procedure. Bootloader unlocking normally wipes user data.

### **Milestone 2 — Build a Droidspaces-compatible kernel**

Use Fairphone's published kernel source.

```
mkdir -p ~/work/fp5
cd ~/work/fp5

repo init \
  -u https://gerrit-public.fairphone.software/manifest \
  -b kernel/15/fp5

repo sync --detach --current-branch --no-tags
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

The above is Fairphone's documented starting point, not the complete Droidspaces build.

Before building, apply the appropriate GKI patches from the Droidspaces documentation and make the required configuration changes.

Build:

```
KBUILD_OUTPUT=build \
  make CC=clang LLVM=1 -j"$(nproc)"
```

The kernel image is generated at:

```
build/arch/arm64/boot/Image
```

Source: [Fairphone kernel build procedure](https://code.fairphone.com/projects/fairphone-5/kernel.html?utm_source=chatgpt.com).

One caveat: building `Image` alone does not necessarily produce a complete flashable FP5 boot image. You must also handle the correct boot image packaging, DTB/DTBO, vendor ramdisk and any required vendor modules according to the exact firmware release.

I would not automate flashing until this is understood.

### **Milestone 3 — Root and install Droidspaces**

First Linux environment

After successfully booting the modified kernel:

1. Install Magisk or your chosen compatible root manager.
2. Install the Droidspaces APK from its official releases.
3. Grant it root access.
4. Enable Daemon Mode.
5. Reboot.
6. Open Settings → Requirements → Check Requirements.

Official installation instructions: [Droidspaces Android installation](https://www.droidspaces.org/docs/installation-android.html?utm_source=chatgpt.com).

Official project and downloads: [droidspaces.org](https://www.droidspaces.org/?utm_source=chatgpt.com).

Don't create your production environment until all mandatory kernel checks pass.

### **Milestone 4 — Install Ubuntu Server**

I'd use Ubuntu 24.04 ARM64 initially.

Why Ubuntu 24.04 rather than 26.04 or Debian testing?

- Stable server ecosystem.
- Familiar `apt` packaging.
- Mature ARM64 support.
- Its systemd 255 is compatible with the older 5.4 kernel's capabilities.
- Plenty of documentation and Docker support.

Create a container with these settings:

| Setting         | Recommendation                  |
| --------------- | ------------------------------- |
| Distribution    | Ubuntu 24.04 ARM64              |
| Init            | systemd                         |
| Network         | NAT initially                   |
| Storage         | Sparse ext4 image               |
| Privileged mode | Avoid unless required           |
| Hardware access | Enable                          |
| Autostart       | Enabled                         |
| Memory limit    | Start without restrictive limit |

Droidspaces recommends sparse ext4 storage because it is more reliable on Android storage than using an ordinary directory as the root filesystem.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.droidspaces.org\&sz=32)

Droidspaces Docs



Once booted, check:

```
uname -a
uname -m
ps -p 1 -o comm=
systemctl is-system-running
findmnt
mount | grep cgroup
```

Expected:

```
aarch64
systemd
```

Also verify:

```
systemctl status
systemctl list-units --type=service
```

At this point, you should have a real Ubuntu userspace with systemd running on the FP5 kernel.

### **Milestone 5 — Set up the server**

Inside Ubuntu:

```
apt update
apt install -y \
    openssh-server \
    curl \
    wget \
    git \
    vim \
    tmux \
    htop \
    iproute2 \
    iputils-ping \
    dnsutils \
    ca-certificates \
    gnupg \
    lsb-release \
    nginx \
    postgresql \
    redis-server \
    nftables \
    wireguard-tools \
    usbutils \
    pciutils
```

Enable the services:

```
systemctl enable --now ssh
systemctl enable --now nginx
systemctl enable --now postgresql
systemctl enable --now redis-server
```

Set up SSH keys, disable password authentication after verifying key-based login, and avoid exposing PostgreSQL and Redis publicly.

For Docker, use the official Docker Engine repository and install:

- `docker-ce`
- `docker-ce-cli`
- `containerd.io`
- `docker-buildx-plugin`
- `docker-compose-plugin`

Then test:

```
docker info
docker run --rm hello-world
docker compose version
```

Do not assume Docker works just because Ubuntu boots. Docker requires working cgroups, storage, namespaces, network filtering and appropriate capabilities.

In particular, test the `overlay2` storage driver, Docker bridge networking and container DNS. These are separate acceptance tests.

## **4. Networking: how to make it behave like a server**

I recommend starting with Droidspaces NAT mode.

It provides:

- A private IP for Ubuntu.
- Independent network interfaces.
- Outbound internet through Android.
- Port forwarding from Android to Ubuntu.
- The ability to follow Wi-Fi, mobile data and Ethernet as the host connection changes.

For example:

| Host port | Container port | Service |
| --------- | -------------- | ------- |
| 2222      | 22             | SSH     |
| 8080      | 80             | HTTP    |
| 8443      | 443            | HTTPS   |

You can configure these in the container settings.

For remote access, I'd use Tailscale rather than exposing SSH to the public internet.

The Droidspaces documentation actually has a complete phone-as-server recipe using Tailscale, SSH, UFW and Fail2Ban.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.droidspaces.org\&sz=32)

Droidspaces Docs



[Droidspaces home-server recipe](https://www.droidspaces.org/docs/cool-things-you-can-do.html?utm_source=chatgpt.com)

### **Network topology options**

**Option A — NAT (recommended initially)**

Android network

Ubuntu container · 172.28.x.x

Use port forwarding or Tailscale for inbound access.

**Option B — Macvlan with USB Ethernet**

Physical Ethernet / LAN

Ubuntu container · LAN IP

Makes the container look like a separate machine on your LAN. Requires a USB Ethernet adapter.

I'd eventually consider a USB-C Ethernet adapter with power delivery passthrough. That gives you more predictable networking than Wi-Fi and allows the phone to remain powered.

See [Droidspaces networking and container settings](https://www.droidspaces.org/docs/features.html?utm_source=chatgpt.com).

## **5. Hardware access**

This is an interesting feature of Droidspaces.

Its Hardware Access option can expose the Android host's device nodes inside the Linux container, including:

- USB devices.
- GPU devices.
- Sensors.
- Input devices.
- Block devices and partitions.
- SD card.

It also has a separate GPU Access option.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.droidspaces.org\&sz=32)

Droidspaces Docs



For the Fairphone 5, I'd approach hardware access as follows:

| Hardware            | Expected approach                                                     |
| ------------------- | --------------------------------------------------------------------- |
| USB serial adapters | Pass through device nodes                                             |
| USB storage         | Device access and filesystem mounts                                   |
| Bluetooth           | Prefer Android host management initially                              |
| Wi-Fi               | Use Android host networking                                           |
| GPU / Adreno        | Investigate GPU Access and Qualcomm userspace compatibility           |
| Sensors             | Expose device nodes where drivers permit                              |
| GPIO                | Only if the hardware and kernel expose an accessible controller       |
| Camera              | Likely needs Android camera HAL integration, not simply `/dev` access |

Important security consideration

I would NOT enable unrestricted Hardware Access on your primary production container without understanding the consequences.

Droidspaces explicitly warns that it exposes raw block devices. A mistaken `mkfs` or `dd` could destroy Android partitions.

My preferred eventual arrangement:

- `ubuntu-server`: SSH, web, database, ordinary Docker services.
- `ubuntu-hw`: selected hardware workloads with Hardware Access enabled.

Both can share selected directories through bind mounts.

This also gives you a cleaner security boundary.

## **6. Docker: an important detail**

Droidspaces has an explicit Docker-inside-container recipe.

It requires:

1. NAT or gateway networking, not host mode.
2. Sparse ext4 storage for `overlay2`.
3. The legacy iptables backend for the Android kernel configuration.
4. Appropriate user namespace support if you want additional Docker sandboxing.

The Droidspaces Ubuntu/Debian installation process handles the iptables backend for its supplied images.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.droidspaces.org\&sz=32)

Droidspaces Docs



For a custom installation, verify:

```
iptables --version
docker info | grep -E 'Storage Driver|Cgroup Driver|Cgroup Version'
```

The expected configuration should include:

```
Storage Driver: overlay2
Cgroup Driver: systemd
Cgroup Version: 2
```

Then test actual container networking:

```
docker run --rm alpine:latest ping -c 3 1.1.1.1
```

And test Compose:

```
docker compose up -d
docker compose ps
```

I would not initially use Kubernetes, k3s or a complicated container orchestration stack. A single Docker Engine with Compose is enough to establish whether the platform works.

## **7. Operational considerations**

A smartphone is not designed to be a 24/7 server. There are some things I'd explicitly test.

| Concern     | Recommendation                                      |
| ----------- | --------------------------------------------------- |
| Boot        | Droidspaces daemon + container Run at Boot          |
| Screen off  | Verify services continue running                    |
| Reboot      | Test automatic recovery                             |
| Battery     | Investigate charge limiting and battery temperature |
| Thermal     | Monitor CPU frequency and thermal throttling        |
| Storage     | Use ext4 sparse image and external backups          |
| Network     | Test Wi-Fi reconnect and Ethernet                   |
| Mobile data | Test NAT and carrier restrictions                   |
| Updates     | Pin known-good kernel and firmware combinations     |
| Recovery    | Preserve stock boot image and recovery procedure    |

For monitoring:

```
# CPU temperature
cat /sys/class/thermal/thermal_zone*/temp

# Memory
free -h

# CPU frequency
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq

# Disk
df -h

# Services
systemctl --failed
```

One particular concern is the battery. For a stationary server, I'd avoid treating continuous 100% charging as harmless. Monitor temperature and investigate whether your firmware provides a charging limit.

## **8. Final implementation roadmap**

Here's how I'd prioritize the project.

**Implementation checklist**

0/13 completed

**Preparation**

Back up Fairphone firmware and unlock bootloader

Identify exact FP5 kernel and firmware revision

**Kernel**

Build Droidspaces-compatible GKI kernel

Boot-test kernel and verify vendor modules

**Runtime**

Install root manager and Droidspaces

Pass all mandatory kernel requirements

**Linux**

Create Ubuntu 24.04 sparse ext4 container

Verify systemd, SSH and automatic startup

**Services**

Install PostgreSQL, Redis and nginx

Install Docker and test overlay2 / networking

**Networking**

Configure Tailscale and firewall

**Hardware**

Test USB and other hardware access separately

**Validation**

Test reboot, thermal behavior and 24/7 operation

## **9. My biggest concern: the FP5 kernel**

I want to emphasize one thing before you start.

I found the official Fairphone 5 kernel source and the Droidspaces GKI instructions, but I did not find an established FP5-specific Droidspaces kernel build in its community-supported device list.

The combination is technically plausible, but **I would not yet consider the FP5 a verified Droidspaces device**.

The biggest risk is not Ubuntu compatibility. It is getting the GKI 5.4 kernel configuration and ABI patches right while preserving all the proprietary Qualcomm/Fairphone modules.

There is also a useful detail: the Droidspaces documentation says 5.4 supports cgroup v2 and Docker, while systemd versions newer than 259 need special handling. Ubuntu 24.04's systemd 255 is therefore a sensible starting point.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://www.droidspaces.org\&sz=32)

Droidspaces Docs



## **10. What I'd do next**

I'd tackle the kernel first, before any OS migration.

I suggest we make the next step a dedicated **Fairphone 5 + Droidspaces kernel feasibility investigation**.

Specifically, establish:

1. Which FP5 firmware/kernel revision you should base the build on.
2. Whether the FP5 GKI source has the required namespace and cgroup features already enabled.
3. Which exact Droidspaces GKI patches apply to this 5.4 kernel.
4. Whether the required changes can be made without rebuilding proprietary vendor modules.
5. How to package and flash the modified kernel safely.

That investigation should produce a reproducible kernel patch/configuration set and a boot/recovery procedure.

Useful starting points:

- [Fairphone 5 kernel source](https://code.fairphone.com/projects/fairphone-5/kernel.html?utm_source=chatgpt.com)
- [Droidspaces GKI kernel guide](https://www.droidspaces.org/docs/kernel-configuration.html?utm_source=chatgpt.com)
- [Droidspaces installation](https://www.droidspaces.org/docs/installation-android.html?utm_source=chatgpt.com)

**My recommendation is to stay on Fairphone OS initially, prove Droidspaces works, and only consider LineageOS later if you have a specific reason to change the Android host.** That minimizes the number of variables while you're solving the hardest problem.