#!/usr/bin/env python3

import struct
import sys

def main(filename):
    with open(filename, "rb") as f:
        segment = struct.unpack("<L", f.read(4))[0]
        cfg_hash = struct.unpack("<L", f.read(4))[0]
        shards = struct.unpack("<H", f.read(2))[0]
        print(f"Last confirmed segment: {segment}, shards status: {shards}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python cursor_reader.py <filename>")
        sys.exit(1)
    main(sys.argv[1])
