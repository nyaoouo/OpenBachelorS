"""Changed official bundles, built from the official original and a small patch.

A patch is `HEAD` (directory length, operation count), one `OPERATION` per step, the bundle directory and the literals.
An operation copies `copied` bytes of the original's decoded data, `shift` bytes after the end of the previous copy,
and then takes the next `literal` bytes of the literals.
"""
from bisect import bisect_right
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from struct import Struct, iter_unpack, pack, unpack_from
from zipfile import ZipFile

from . import gacha_bundle
from ..util import startup_progress


BLOCK_SIZE = 128 * 1024
HEAD, OPERATION = Struct(">II"), Struct(">iII")


def _read_blocks(bundle):
    """(raw start, raw size, offset, stored size, flags) of each data block."""
    _, index, offset = gacha_bundle.read_directory(bundle)
    count, = unpack_from(">I", index, 16)
    blocks, start = [], 0
    for size, stored, flags in iter_unpack(">IIH", index[20:20 + count * 10]):
        blocks.append((start, size, offset, stored, flags))
        start, offset = start + size, offset + stored
    return blocks


def _bundle(original, directory, rows, chunks):
    """The bundle with these data blocks, its header and layout as `gacha_bundle.stored_bundle` writes them."""
    header = original.index(b"\0", original.index(b"\0", 12) + 1) + 1
    aligned = unpack_from(">I", original, header + 16)[0] & 0x200
    index = b"".join((bytes(16), pack(">I", len(rows)), *(pack(">IIH", *row) for row in rows), directory))
    prefix_size = (header + 35) & ~15 if aligned else header + 20
    index_size = (len(index) + 15) & ~15 if aligned else len(index)
    total = prefix_size + index_size + sum(row[1] for row in rows)
    prefix = original[:header] + pack(">QIII", total, len(index), len(index), 0x40 | aligned)
    return b"".join((prefix.ljust(prefix_size, b"\0"), index.ljust(index_size, b"\0"), *chunks))


def apply(original: bytes, patch: bytes) -> bytes:
    """Build the changed bundle; blocks the patch copies whole stay compressed, the rest is written uncompressed."""
    blocks = _read_blocks(original)
    starts = [block[0] for block in blocks]
    source = memoryview(original)
    directory_size, count = HEAD.unpack_from(patch)
    literals = HEAD.size + count * OPERATION.size + directory_size
    directory = patch[literals - directory_size:literals]
    rows, chunks, pending, written, end = [], [], bytearray(), 0, 0

    @lru_cache(maxsize=8)
    def decoded(number):
        _, size, offset, stored, flags = blocks[number]
        startup_progress.tick()
        codec = flags & gacha_bundle.COMPRESSION_MASK
        data = source[offset:offset + stored]
        data = gacha_bundle.decode_lz4(data, swapped=codec == 4) if codec else data
        if len(data) != size:
            raise ValueError("A block of the original bundle has another length")
        return data

    def flush():
        nonlocal written
        position = 0
        while position < len(pending):
            size = min(len(pending) - position, BLOCK_SIZE - written % BLOCK_SIZE)
            rows.append((size, size, 0))
            chunks.append(bytes(pending[position:position + size]))
            position, written = position + size, written + size
        pending.clear()

    for shift, copied, literal in OPERATION.iter_unpack(patch[HEAD.size:literals - directory_size]):
        start = end + shift
        end = start + copied
        number = bisect_right(starts, start) - 1
        while start < end:
            first, size, offset, stored, flags = blocks[number]
            if start == first and first + size <= end:
                flush()
                rows.append((size, stored, flags))
                chunks.append(source[offset:offset + stored])
                written += size
            else:
                pending += decoded(number)[start - first:end - first]
            start, number = first + size, number + 1
        pending += patch[literals:literals + literal]
        literals += literal
    flush()
    return _bundle(original, directory, rows, chunks)


def build_member(row: dict, original: Path, patches: bytes) -> bytes:
    """The bundle of a patched catalog row, from the official archive and the package's patches."""
    with ZipFile(BytesIO(patches)) as package:
        patch = package.read(row["path"].rsplit("/", 1)[1])
    with ZipFile(original) as package:
        member = package.read(row["original"]["member"])
    return apply(member, patch)
