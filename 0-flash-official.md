Absolutely. I'd make this a **Stage 0: restore and establish a trusted stock baseline** before touching root, kernels, or Droidspaces.

Because this is a second-hand phone, I agree with your reasoning. A factory reset is not enough: it only erases user data. It does not restore a modified boot image, vendor partitions, recovery, or other firmware components.

The correct approach is to use Fairphone's official **full factory fastboot package**.

Official Fairphone package

As of December 16, 2026, Fairphone lists this as the current FP5 release:

**Fairphone 5 — Android 15**

# **FP5.VT34.C.120**

Released November 23, 2026 · Security patch November 5, 2026

**Package:** `FP5-VT34-factory.zip`

**SHA-256:**

```
5a2a3952548f401cce740e2106365108eac46d6fee1d0b34e8d23f3862750622
```

Official download: [FP5-VT34-factory.zip](https://android-builds.fairphone.com/FP5/A15/FP5-VT34-factory.zip?utm_source=chatgpt.com)

Source: [Fairphone manual Android installation instructions](https://us.support.fairphone.com/hc/en-us/articles/38170525880594-How-to-manually-install-Android-on-your-Fairphone?utm_source=chatgpt.com).

I recommend this rather than an OTA update, recovery factory reset, or an unofficial ROM-to-stock migration procedure.

## **1. Prepare your Ubuntu workstation**

Install the Android platform tools:

```
sudo apt update
sudo apt install -y android-tools-adb android-tools-fastboot unzip curl
```

Download the official package:

```
mkdir -p ~/work/fairphone5-stock
cd ~/work/fairphone5-stock

curl -fL \
  -o FP5-VT34-factory.zip \
  https://android-builds.fairphone.com/FP5/A15/FP5-VT34-factory.zip
```

Verify its integrity:

```
echo "5a2a3952548f401cce740e2106365108eac46d6fee1d0b34e8d23f3862750622  FP5-VT34-factory.zip" \
  | sha256sum -c -
```

Expected:

```
FP5-VT34-factory.zip: OK
```

Do not proceed if the checksum fails.

Extract it:

```
mkdir factory
unzip FP5-VT34-factory.zip -d factory
cd factory

find . -maxdepth 2 -type f | sort
```

You should find the FP5 flashing script for Linux, typically named `flash_fp5.sh`.

Before executing it, inspect the script:

```
less flash_fp5.sh
```

In particular, look for:

- Which partitions it flashes.
- Whether it wipes userdata.
- Whether it modifies bootloader lock state.
- Whether it performs integrity checks.
- Whether it automatically reboots.

This is worth doing because we're deliberately establishing a clean baseline, not merely updating an existing installation.

## **2. Prepare the Fairphone 5**

First, charge it to at least 80%.

Remove the SIM and microSD card.

If the currently installed OS boots:

1. Enable Developer options.
2. Enable OEM unlocking.
3. Enable USB debugging.

Connect it to your workstation.

```
adb devices
```

Then reboot to bootloader:

```
adb reboot bootloader
```

Alternatively, power off and enter fastboot mode using the hardware buttons.

Check:

```
fastboot devices
fastboot getvar product
fastboot getvar unlocked
fastboot flashing get_unlock_ability
```

The exact responses vary by bootloader version, but you want to establish:

- The device is an FP5.
- Whether the bootloader is already unlocked.
- Whether unlocking is permitted.

### **Unlock the bootloader if necessary**

If it is locked and unlocking is permitted:

```
fastboot flashing unlock
```

Confirm the unlock request on the phone.

This erases user data

If unlocking is unavailable, don't try random OEM commands or bypass procedures. We should first identify the current bootloader state.

Official instructions: [Fairphone Support](https://support.fairphone.com/?utm_source=chatgpt.com).

## **3. Flash official Fairphone OS**

Once the bootloader is unlocked and the phone is in fastboot mode:

```
cd ~/work/fairphone5-stock/factory
```

Make the Linux script executable:

```
chmod +x ./flash_fp5.sh
```

Run it:

```
./flash_fp5.sh
```

Follow its prompts and don't disconnect the USB cable.

The official factory script should handle the partition flashing sequence for the FP5. I recommend using it unmodified rather than manually issuing a long list of `fastboot flash` commands.

**Important:** Don't copy instructions from Fairphone's source-build guide that disable `INTEGRITY_CHECK` or `AUTO_REBOOT`. Those modifications are for flashing custom-built Fairphone OS images, not the normal official factory restoration procedure.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://code.fairphone.com\&sz=32)

Build Instructions — Fairphone Open Source+1



## **4. First boot and verification**

After flashing:

1. Let Android boot completely.
2. Complete the initial setup.
3. Connect to Wi-Fi.
4. Check for additional official OTA updates.
5. Install any subsequent official updates.

Check the build:

```
adb shell getprop ro.product.model
adb shell getprop ro.build.display.id
adb shell getprop ro.build.version.security_patch
adb shell uname -a
```

You should see:

- Fairphone 5 as the device model.
- `FP5.VT34.C.120` as the initial restored build.
- November 2026 security patch, unless a newer official OTA has been installed.

Also check:

```
fastboot getvar unlocked
```

I recommend leaving the bootloader unlocked for now. We will need it unlocked for the subsequent kernel/root work anyway.

## **5. What does this restoration actually establish?**

There are two different levels of confidence:

| Level                   | What it establishes                                                                  |
| ----------------------- | ------------------------------------------------------------------------------------ |
| Factory restoration     | Official signed Fairphone OS and firmware partitions restored by the factory package |
| Hardware-level recovery | Additional investigation of bootloader, low-level firmware and device trust state    |

For our purposes, the first is the right starting point.

A factory package is not the same as Qualcomm EDL-level reprogramming of every component. If the previous owner tampered with the bootloader itself, device security configuration, or other components not covered by the package, we cannot claim that those have been independently verified.

Nevertheless, a checksum-verified official factory flash is a substantial improvement over simply trusting the installed OS.

## **6. Before proceeding, I want to establish your current state**

Since this is second-hand hardware, let's avoid assuming that its current OS is even bootable.

**Does the Fairphone currently boot into Android?**

**Current phone state**

Yes, boots into Android (unknown ROM)

Yes, but it runs LineageOS / /e/OS / another custom ROM

Only boots into recovery or fastboot

Haven't checked yet

**Your flashing workstation**

Ubuntu Linux

macOS

Windows

Continue

I'd rather get the restoration right once, then use that known-good baseline for the kernel engineering work.