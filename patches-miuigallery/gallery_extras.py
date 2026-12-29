#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

"""Changes to the gallery that cannot be done with a smali patch.

 - Add the classes of micloud-sdk to the app, so that it does not depend on
   the library. They are the classes.dex of RtMiCloudSDK.apk, so extract the
   media editor and micloud-sdk before the gallery.
 - Answer to the action that the Leica camera uses to open the last photo,
   in the place of the one of Mi Share. The string is in a binary manifest,
   so the new one cannot be longer.
 - Open the videos of other apps. The player of the gallery can show them, but
   the manifest only offers it for images. Copy the <data> that already has
   the type of the videos to the filter of VIEW.
"""

import struct
from os import path
from zipfile import ZipFile

OLD_ACTION = 'com.miui.mishare.connectivity.action.REVIEW'
NEW_ACTION = 'android.provider.action.REVIEW'

VIEW_ACTION = 'android.intent.action.VIEW'
VIEW_TYPE = 'vnd.android.cursor.dir/video'
VIDEO_TYPE = 'video/*'

MICLOUD_APK = (
    '../../../vendor/xiaomi/myron-miuicamera/proprietary/'
    'system/priv-app/RtMiCloudSDK/RtMiCloudSDK.apk'
)


def encode(text, size):
    data = struct.pack('<H', len(text)) + text.encode('utf-16-le') + b'\0\0'
    return data.ljust(size, b'\0')


def encode_utf8(text, size):
    data = bytes([len(text), len(text)]) + text.encode() + b'\0'
    return data.ljust(size, b'\0')


def replace_string(data, old, new):
    if len(new) > len(old):
        raise ValueError(f'{new} is longer than {old}')

    for function in (encode, encode_utf8):
        current = function(old, 0)
        if data.count(current) == 1:
            return data.replace(current, function(new, len(current)))

    raise ValueError(f'cannot find {old}')


def string_index(data, text):
    # The string pool is the first chunk of the document
    _, header, _, count, _, flags, start, _ = struct.unpack_from(
        '<HHIIIIII', data, 8
    )
    current = (encode_utf8 if flags & 0x100 else encode)(text, 0)
    for i in range(count):
        (offset,) = struct.unpack_from('<I', data, 8 + header + 4 * i)
        if data.startswith(current, 8 + start + offset):
            return i
    raise ValueError(f'cannot find {text}')


def add_mime_type(data, action, after, new):
    """Copy the <data> of a type to the filters of an action, after another."""
    tag, action, after, new = (
        string_index(data, text) for text in ('action', action, after, new)
    )
    element = position = current = None
    pos = 8
    while pos < len(data):
        kind, _, size = struct.unpack_from('<HHI', data, pos)
        # A start tag with one attribute, and its end tag
        if kind == 0x0102 and size == 56:
            (name,) = struct.unpack_from('<I', data, pos + 20)
            (value,) = struct.unpack_from('<I', data, pos + 44)
            end = pos + size
            end += struct.unpack_from('<I', data, end + 4)[0]
            if name == tag:
                current = value
            elif value == new:
                element = element or data[pos:end]
            elif value == after and current == action:
                if position:
                    raise ValueError('more than one filter')
                position = end
        pos += size
    if not element or not position:
        raise ValueError('cannot add the type')
    data = data[:position] + element + data[position:]
    return data[:4] + struct.pack('<I', len(data)) + data[8:]


def blob_fixup(ctx, file, file_path, *args, tmp_dir=None, **kwargs):
    micloud_apk = path.join(ctx.module_dir, MICLOUD_APK)
    if not path.isfile(micloud_apk):
        raise ValueError('extract the micloud-sdk section before the gallery')

    with ZipFile(micloud_apk) as z, open(
        path.join(tmp_dir, 'classes5.dex'), 'wb'
    ) as f:
        f.write(z.read('classes.dex'))

    manifest = path.join(tmp_dir, 'AndroidManifest.xml')
    with open(manifest, 'rb') as f:
        data = f.read()
    with open(manifest, 'wb') as f:
        data = replace_string(data, OLD_ACTION, NEW_ACTION)
        f.write(add_mime_type(data, VIEW_ACTION, VIEW_TYPE, VIDEO_TYPE))
