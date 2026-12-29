#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

"""Make the micloud-sdk library optional in a binary AndroidManifest.xml.

apktool cannot decode the resources of these apps and build them again, so
the binary manifest is edited in place: the <uses-library> of micloud-sdk is
replaced with a copy of another one that has required="false".
"""

import struct
from os import path

XML = 0x0003
STRING_POOL = 0x0001
START_ELEMENT = 0x0102
UTF8 = 0x100


def read_strings(data, pos):
    _, header, _, count, _, flags, start, _ = struct.unpack_from(
        '<HHIIIIII', data, pos
    )
    strings = []
    for i in range(count):
        (offset,) = struct.unpack_from('<I', data, pos + header + 4 * i)
        p = pos + start + offset
        if flags & UTF8:
            # Length in characters, then in bytes
            p += 2 if data[p] & 0x80 else 1
            size = data[p]
            p += 1
            if size & 0x80:
                size = (size & 0x7F) << 8 | data[p]
                p += 1
            strings.append(data[p : p + size].decode('utf-8', 'replace'))
        else:
            (size,) = struct.unpack_from('<H', data, p)
            p += 2
            if size & 0x8000:
                (low,) = struct.unpack_from('<H', data, p)
                size = (size & 0x7FFF) << 16 | low
                p += 2
            strings.append(
                data[p : p + 2 * size].decode('utf-16-le', 'replace')
            )
    return strings


def read_attributes(data, pos, strings):
    start, size, count = struct.unpack_from('<HHH', data, pos + 24)
    attributes = {}
    for i in range(count):
        p = pos + 16 + start + size * i
        (name,) = struct.unpack_from('<I', data, p + 4)
        (value,) = struct.unpack_from('<I', data, p + 16)
        attributes[strings[name]] = (p, value)
    return attributes


def make_library_optional(data, library):
    kind, pos, total = struct.unpack_from('<HHI', data, 0)
    if kind != XML or total != len(data):
        raise ValueError('not a binary manifest')

    strings = []
    template = target = None
    while pos < total:
        kind, _, size = struct.unpack_from('<HHI', data, pos)
        if kind == STRING_POOL:
            strings = read_strings(data, pos)
        elif kind == START_ELEMENT:
            (name,) = struct.unpack_from('<I', data, pos + 20)
            if strings[name] == 'uses-library':
                attributes = read_attributes(data, pos, strings)
                required = attributes.get('required')
                if strings[attributes['name'][1]] == library:
                    target = (pos, size, attributes)
                elif len(attributes) == 2 and required and not required[1]:
                    template = template or (pos, size, attributes)
        pos += size

    if target is None or template is None:
        raise ValueError(f'cannot make {library} optional')
    if 'required' in target[2]:
        raise ValueError(f'{library} already says if it is required')

    element = bytearray(data[template[0] : template[0] + template[1]])
    name = template[2]['name'][0] - template[0]
    # Raw value and typed value of android:name
    struct.pack_into('<I', element, name + 8, target[2]['name'][1])
    struct.pack_into('<I', element, name + 16, target[2]['name'][1])
    # Line number
    element[8:12] = data[target[0] + 8 : target[0] + 12]

    data = data[: target[0]] + bytes(element) + data[target[0] + target[1] :]
    return data[:4] + struct.pack('<I', len(data)) + data[8:]


def blob_fixup(ctx, file, file_path, *args, tmp_dir=None, **kwargs):
    manifest = path.join(tmp_dir, 'AndroidManifest.xml')
    with open(manifest, 'rb') as f:
        data = f.read()
    with open(manifest, 'wb') as f:
        f.write(make_library_optional(data, 'micloud-sdk'))
