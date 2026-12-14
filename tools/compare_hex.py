#!/usr/bin/env python3
"""Validate XC8 Intel HEX records, ignore record layout and compare flash/config bytes."""
from hashlib import sha256
from pathlib import Path
import sys


def image(path):
    memory = {}
    offset = 0
    done = False
    for i, line in enumerate(path.read_text('ascii').splitlines(), 1):
        record = bytes.fromhex(line[1:])
        if done or not line.startswith(':') or len(record)<5 or len(record)!=5+record[0] or sum(record)%256:
            raise ValueError(f'{path}:{i} malformed or failed checksum')
        addr, kind = int.from_bytes(record[1:3],'big'), record[3]
        data = record[4:-1]
        if kind == 0:
            for j, value in enumerate(data,offset+addr):
                if j in memory:
                    raise ValueError(f'overlap at {j:#x}')
                memory[j] = value
        elif kind == 1 and not data and not addr:
            done = True
        elif kind == 4 and len(data)==2 and not addr:
            offset = int.from_bytes(data,'big')<<16
        else:
            raise ValueError(f'unsupported record {kind} on line {i}')
    if not done or 0 not in memory or 0x300000 not in memory:
        raise ValueError('missing EOF, reset or PIC configuration')
    digest = sha256(b''.join(k.to_bytes(4,'big')+bytes([v]) for k,v in sorted(memory.items())))
    print(path, len(memory), digest.hexdigest())
    return memory


if __name__ == '__main__':
    if len(sys.argv)!=3:
        sys.exit('usage: compare_hex.py expected.hex rebuilt.hex')
    if image(Path(sys.argv[1])) != image(Path(sys.argv[2])):
        sys.exit('different program or configuration bytes')
