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


## **1. Prepare your Ubuntu workstation**

Install the Android platform tools:

```
sudo apt update
sudo apt install -y android-tools-adb android-tools-fastboot unzip curl
```

Extract the package:

```
mkdir factory
unzip FP5-VT34-factory.zip -d factory
cd factory
```

## **2. Prepare the Fairphone 5**

First, charge it to at least 80%.

Remove the SIM and microSD card.

Before entering fastboot mode:

1. Open the [Fairphone bootloader unlocking code tool](https://www.fairphone.com/bootloader-unlocking-code-for-fairphone).
2. On the phone, dial `*#06#` to get IMEI 1 and the serial number.
3. Enter those values into the tool to get the verification code.
4. Open **Settings → About phone**.
5. Find **Build number**.
6. Tap **Build number** seven times to enable Developer options.
7. Go to **Settings → System → Developer options**.
8. Find **OEM unlocking**.
9. Enable it and confirm the warning.

Enter fastboot mode using the hardware buttons:

1. Keep USB connected to the workstation
2. Hold **Power** for 10 seconds, the phone will power off then auto power on
3. So, immediately hold **Volume Down** after screen off

Check:

```
fastboot devices
fastboot getvar product
fastboot getvar unlocked
fastboot flashing get_unlock_ability
```

### **Unlock the bootloader if necessary**

If it is locked and unlocking is permitted:

```
fastboot flashing unlock
fastboot flashing unlock_critical
```

Confirm the unlock request on the phone.

This erases user data. Enter bootloader again if the phone reboots.

## **3. Flash official Fairphone OS**

Once the bootloader is unlocked and the phone is in fastboot mode:

```
cd ~/work/fairphone5-stock/factory
```

Run the script (name may vary):

```
./flash_fp5.sh
```

Follow its prompts and don't disconnect the USB cable.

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