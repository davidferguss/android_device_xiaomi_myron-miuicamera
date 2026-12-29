# Leica camera, media editor and gallery for myron

Device tree for the POCO F8 Ultra (myron) that adds:

- the Xiaomi camera with its Leica looks (MiuiCamera), from the Xiaomi 17
  (pudding) China build OS4.0.2.0.XPCCNXM;
- the Xiaomi media editor (MIMediaEditorGlobal) with its Leica watermarks and
  filters, and the micloud-sdk library it needs (RtMiCloudSDK), from the
  Xiaomi 17T Pro (warhol) global build OS4.0.7.0.XPSMIXM;
- the Xiaomi gallery (MiuiGallery) 4.3.1.9-global, as the default gallery.

This is not the gallery of HyperOS 4, which is a Flutter and Rust app that
needs the HyperOS framework and about 440 system libraries.

The blobs are not hosted publicly. Extract them yourself from Xiaomi's
official packages, as described below. `extract-files.py` patches some of them
and checks every patched file against the SHA-1 pinned in
`proprietary-files.txt`, so you get exactly the files we tested.

## Requirements

- An Android source tree with this repository at
  `device/xiaomi/myron-miuicamera`, and `tools/extract-utils` and
  `prebuilts/extract-tools` from LineageOS. We tested with extract-utils
  `cb18917` and extract-tools `aaeb969` (apktool 3.0.3). Another apktool
  version may build different dex files and fail the hash check.
- `fsck.erofs` on your `PATH` (the `erofs-utils` package).
- About 40 GB of free disk space next to the two packages (21 GB and 16 GB of
  dumps). You can delete the dumps afterwards.
- The two official full OTA packages:

  | Device | File | Size (bytes) | SHA-256 |
  |---|---|---|---|
  | Xiaomi 17 (pudding) | `pudding-ota_full-OS4.0.2.0.XPCCNXM-user-17.0-7160861356.zip` | 8471057755 | `be730b23a61c7c2bbef6339242bb41185af2eed0b051322ba54554192869ff83` |
  | Xiaomi 17T Pro (warhol) | `warhol_global-ota_full-OS4.0.7.0.XPSMIXM-user-17.0-755d1779f0.zip` | 8305209530 | `3b38b9e26751c507c003bdbb636884b830f4d287fcbf0091d2786f407c375cca` |

  Check them with `sha256sum` before extracting.
- The gallery, which is not part of those packages: `MiuiGallery.apk` from
  [Harshith-10/vendor_xiaomi_miuigallery](https://github.com/Harshith-10/vendor_xiaomi_miuigallery),
  with SHA-1 `127d0cde223372c4d54c294793cbcfaa39e49be9`.

## Extracting

extract-utils reads one source per run, so extract in three runs, each limited
to the sections of `proprietary-files.txt` that come from it. Keep this order:
the gallery takes the micloud-sdk classes from the second run. A run limited
with `--section` does not clean the vendor directory first, so start without
`vendor/xiaomi/myron-miuicamera`, or remove it.

```sh
cd device/xiaomi/myron-miuicamera

# 1. Leica camera, from pudding
./extract-files.py --keep-dump --section '*pudding*' \
    /path/to/pudding-ota_full-OS4.0.2.0.XPCCNXM-user-17.0-7160861356.zip

# 2. Media editor and micloud-sdk, from warhol
./extract-files.py --keep-dump --section '*warhol*' \
    /path/to/warhol_global-ota_full-OS4.0.7.0.XPSMIXM-user-17.0-755d1779f0.zip

# 3. Gallery, from a folder with the APK
mkdir -p /path/to/gallery/system/app/MiuiGallery
cp /path/to/MiuiGallery.apk /path/to/gallery/system/app/MiuiGallery/
./extract-files.py --section '*Gallery*' /path/to/gallery
```

`--keep-dump` keeps each dump next to its package, in a folder with the same
name without `.zip`. Later runs reuse it and finish in seconds. Without it,
extract-utils dumps into `$TMPDIR`, which is often in RAM and too small.

### What to expect

On the first extraction, extract-utils prints in red
`pinned file not found in backup, trying source` for each patched file. That
is normal: the vendor directory is still empty. Every patched file must then
show the pinned hashes in green:

```
system/priv-app/MiuiCamera/MiuiCamera.apk: found pinned file with hash a9301adf… and fixup hash 52d356ba…
system/app/MIMediaEditorGlobal/MIMediaEditorGlobal.apk: found pinned file with hash dfa52c11… and fixup hash 7e3c6796…
system/priv-app/RtMiCloudSDK/RtMiCloudSDK.apk: found pinned file with hash 9ebcd8ef…
system/app/MiuiGallery/MiuiGallery.apk: found pinned file with hash 127d0cde… and fixup hash a0641f3f…
```

If a line says `expected to have fixup hash … but instead have fixup hash …`,
your result differs from ours. Usually the package or the apktool version is
not the one listed above. Do not build with it.

The result is `vendor/xiaomi/myron-miuicamera`: 16 blobs, `Android.bp`,
`Android.mk`, `BoardConfigVendor.mk` and `myron-miuicamera-vendor.mk`.

## Building

`device/xiaomi/myron` must include this tree:

```make
# BoardConfig.mk
include device/xiaomi/myron-miuicamera/BoardConfig.mk

# device.mk
$(call inherit-product, device/xiaomi/myron-miuicamera/device.mk)
```

The camera also uses `libmialgoengine_custom.so` and `libmicamera_adapter.so`,
which are patched and pinned in `device/xiaomi/myron`, not here.

The media editor and the gallery are installed in `system/app` and signed with
your platform key. RtMiCloudSDK keeps Xiaomi's signature (`PRESIGNED`) and goes
to `system/priv-app`.

## Default apps

The gallery opens images, videos and the last photo of the camera, and the media
editor edits the images. Android only sets this on the first boot after a clean install.
After an update, choose them once in the "Open with" dialog. Other galleries,
such as Google Photos, can stay installed.

## Using the media editor

The editor has no launcher icon. Open a photo in any gallery and tap **Edit**.
In the list of editors, Xiaomi's entry is also called **Edit** (*Editar* in
Spanish); the app behind it is **Gallery Editor** (*Editor de Galería*).
Videos work too, when the gallery passes them as files.

The watermark text comes from the photo's camera metadata, so photos taken on
myron keep the POCO F8 Ultra branding.

The AI tools (eraser, cutout, bokeh and sky) run on the device and need no
Xiaomi account. The editor downloads their models and libraries from Xiaomi,
so the first use needs an Internet connection. The rule in
`sepolicy/private/platform_app.te` lets the editor load those libraries.
Without it the tools open but fail.

## What the patches do

The editor offers its Leica tools only on the devices in its own lists. The
patches in `patches-mediaeditor/` change, inside the editor process only:

- `0001`: on myron, report `popsicle` (Xiaomi 17 Pro Max, also SM8850) as
  `Build.DEVICE`;
- `0002`: on myron, read `ro.product.mod_device` as `myron_global`, which this
  ROM does not set;
- `0003`: on myron, leave out the AI modules that run in Xiaomi's cloud. Xiaomi
  turns them on for `popsicle`, and they ask for a Xiaomi account. The eraser
  and the cutout use the models on the device instead.

`patches/` holds the MiuiCamera patches.

`patches-miuigallery/` lets the gallery run without HyperOS. It adds the
framework classes that AOSP does not have and the micloud-sdk classes, uses
the haptics of Android, answers to the action that the camera uses to open the
last photo, and offers its player for the videos of other apps. The private
album of Xiaomi needs the password app of HyperOS, so the private gallery of
SkylineUI Lab takes its place. On a ROM without it, the private album does
nothing.

After apktool rebuilds a patched APK, `extract-files.py` sorts the entries of
the zip by name. Without that, apktool stores them in a different order on
each run and machine, and the SHA-1 changes even though the contents are the
same.

If you change a patch, extract again and put the new patched SHA-1 in
`proprietary-files.txt`. The red line gives it to you.

## Legal

The blobs belong to Xiaomi, and the Leica assets to Leica. This repository
does not distribute them. Extract them from your own copy of Xiaomi's
packages.
