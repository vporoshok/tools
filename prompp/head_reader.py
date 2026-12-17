#!/usr/bin/env python3

import argparse
import pathlib
import struct
import sys
import uuid
from io import BytesIO
from datetime import datetime, UTC


def read_optional_uint64(f):
    """Читает опциональное uint64: сначала bool (1 байт), потом значение при необходимости"""
    flag_bytes = f.read(1)
    if not flag_bytes:
        return None
    flag = struct.unpack("<B", flag_bytes)[0]
    if flag == 0:
        return None
    value_bytes = f.read(4)
    if len(value_bytes) < 4:
        return None
    return struct.unpack("<L", value_bytes)[0]

def ts_to_str(ms):
    """Преобразует timestamp (в миллисекундах) в строку"""
    if ms == 0:
        return "0"
    try:
        t = datetime.fromtimestamp(ms / 1000.0, UTC)
        return t.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    except (OSError, ValueError):
        return f"{ms}"

statuses = [
    "new",
    "rotated",
    # Deprecated
    "corrupted",
    "persisted",
    "active",
]

def read_record(f):
    size_bytes = f.read(1)
    if not size_bytes:
        return None  # EOF
    size = struct.unpack("<B", size_bytes)[0]

    data = f.read(size)
    if len(data) != size:
        raise EOFError(f"Unexpected EOF: expected {size} bytes, got {len(data)}")

    r = BytesIO(data)

    record = {}
    try:
        # id — 16 байт UUID
        raw_uuid = r.read(16)
        if len(raw_uuid) < 16:
            raise EOFError("not enough bytes for UUID")
        record["id"] = str(uuid.UUID(bytes=raw_uuid))

        record["numberOfShards"] = struct.unpack("<H", r.read(2))[0]
        record["createdAt"] = ts_to_str(struct.unpack("<q", r.read(8))[0])
        record["updatedAt"] = ts_to_str(struct.unpack("<q", r.read(8))[0])
        record["deletedAt"] = ts_to_str(struct.unpack("<q", r.read(8))[0])
        record["corrupted"] = bool(struct.unpack("<B", r.read(1))[0])
        record["status"] = statuses[struct.unpack("<B", r.read(1))[0]]
        record["lastAppendedSegmentID"] = read_optional_uint64(r)

    except struct.error as e:
        raise EOFError(f"Corrupted record structure: {e}")

    return record

def read(filename, print_raw):
    m = {}
    with open(filename, "rb") as f:
        version_bytes = f.read(8)
        if not version_bytes:
            print("EOF or corrupted data", file=sys.stderr)
        version = struct.unpack("<Q", version_bytes)[0]
        if version != 2:
            print(f"Unsupported file version {version}", file=sys.stderr)
        index = 0
        while True:
            try:
                record = read_record(f)
                if record is None:
                    break
                m[record["id"]] = record
                if print_raw:
                    print(f"Record #{index}:")
                    for k, v in record.items():
                        print(f"  {k}: {v}")
                    print()
                index += 1
            except EOFError as e:
                print(f"EOF or corrupted data: {e}", file=sys.stderr)
                break

    return m

def main(filename, print_raw, print_total, print_deleted):
    heads = read(filename, print_raw)
    statuses = {}
    for record in heads.values():
        if not print_deleted and record["deletedAt"] != "0":
            continue

        print(f"{record["id"]} {record["createdAt"]} {record["status"]} {"corrupted" if record["corrupted"] else "ok"}")

        if not print_total:
            continue

        if record["status"] not in statuses:
            statuses[record["status"]] = {"total": 0, "corrupted": 0}

        statuses[record["status"]]["total"] += 1
        if record["corrupted"]:
            statuses[record["status"]]["corrupted"] += 1

    if print_total:
        total = ""
        skip_prefix = True
        for s, counters in statuses.items():
            if not skip_prefix:
                total += ", "
            t = counters["total"]
            c = f"/{counters["corrupted"]}" if counters["corrupted"] > 0 else ""
            total += f"{s}({t}{c})"
            skip_prefix = False
        print(f"Total: {total}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Parse and print info from Promo++ catalog of heads."
    )
    parser.add_argument("filename", type=pathlib.Path)
    parser.add_argument("-r", "--raw", action="store_true")
    parser.add_argument("-t", "--total", action="store_true")
    parser.add_argument("-d", "--deleted", action="store_true")
    args = parser.parse_args()
    main(args.filename, args.raw, args.total, args.deleted)

