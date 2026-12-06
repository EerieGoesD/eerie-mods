"""Decode and encode the pause map's 16x16 4-bit icons.

Each icon is uploaded to the GS as a 16x8 PSMCT32 image (512 bytes, the IMAGE
GIF packet that follows the TRXREG 16x8 setup). In GS memory that is two
blocks: block 0 holds the 16-colour palette (CSM1: entries 0-7 on row 0,
8-15 on row 1, x 0-7), block 1 holds the 16x16 PSMT4 pixels.
"""
BT32 = [[0, 1, 4, 5, 16, 17, 20, 21], [2, 3, 6, 7, 18, 19, 22, 23],
        [8, 9, 12, 13, 24, 25, 28, 29], [10, 11, 14, 15, 26, 27, 30, 31]]
CT32 = [[0, 1, 4, 5, 8, 9, 12, 13], [2, 3, 6, 7, 10, 11, 14, 15],
        [16, 17, 20, 21, 24, 25, 28, 29], [18, 19, 22, 23, 26, 27, 30, 31],
        [32, 33, 36, 37, 40, 41, 44, 45], [34, 35, 38, 39, 42, 43, 46, 47],
        [48, 49, 52, 53, 56, 57, 60, 61], [50, 51, 54, 55, 58, 59, 62, 63]]
_ct4 = [
    [0, 8, 32, 40, 64, 72, 96, 104, 2, 10, 34, 42, 66, 74, 98, 106, 4, 12, 36, 44, 68, 76, 100, 108, 6, 14, 38, 46, 70, 78, 102, 110],
    [16, 24, 48, 56, 80, 88, 112, 120, 18, 26, 50, 58, 82, 90, 114, 122, 20, 28, 52, 60, 84, 92, 116, 124, 22, 30, 54, 62, 86, 94, 118, 126],
    [65, 73, 97, 105, 1, 9, 33, 41, 67, 75, 99, 107, 3, 11, 35, 43, 69, 77, 101, 109, 5, 13, 37, 45, 71, 79, 103, 111, 7, 15, 39, 47],
    [81, 89, 113, 121, 17, 25, 49, 57, 83, 91, 115, 123, 19, 27, 51, 59, 85, 93, 117, 125, 21, 29, 53, 61, 87, 95, 119, 127, 23, 31, 55, 63],
    [192, 200, 224, 232, 128, 136, 160, 168, 194, 202, 226, 234, 130, 138, 162, 170, 196, 204, 228, 236, 132, 140, 164, 172, 198, 206, 230, 238, 134, 142, 166, 174],
    [208, 216, 240, 248, 144, 152, 176, 184, 210, 218, 242, 250, 146, 154, 178, 186, 212, 220, 244, 252, 148, 156, 180, 188, 214, 222, 246, 254, 150, 158, 182, 190],
    [129, 137, 161, 169, 193, 201, 225, 233, 131, 139, 163, 171, 195, 203, 227, 235, 133, 141, 165, 173, 197, 205, 229, 237, 135, 143, 167, 175, 199, 207, 231, 239],
    [145, 153, 177, 185, 209, 217, 241, 249, 147, 155, 179, 187, 211, 219, 243, 251, 149, 157, 181, 189, 213, 221, 245, 253, 151, 159, 183, 191, 215, 223, 247, 255],
]
CT4 = _ct4 + [[v + 256 for v in row] for row in _ct4]


def word32(x, y):
    """Word index of CT32 pixel (x, y) in a 64-wide buffer starting at block 0."""
    return (BT32[(y >> 3) & 3][(x >> 3) & 7] << 6) + CT32[y & 7][x & 7]


def upload_order():
    """GS word index for each 32-bit word of the 16x8 upload, in upload order."""
    return [word32(x, y) for y in range(8) for x in range(16)]


def decode(payload):
    """512-byte upload -> (palette[16] of RGBA bytes, pixels[16][16] indexes)."""
    mem = {}
    for i, wi in enumerate(upload_order()):
        mem[wi] = payload[4 * i:4 * i + 4]
    pal = [mem[word32(x, y)] for y in range(2) for x in range(8)]
    px = []
    for y in range(16):
        row = []
        for x in range(16):
            n = (1 << 9) + CT4[y][x]
            wd = int.from_bytes(mem[n >> 3], "little")
            row.append((wd >> (4 * (n & 7))) & 15)
        px.append(row)
    return pal, px


def encode(payload, pal, px):
    """Write palette (16 RGBA tuples) and pixels (16x16 indexes) into a copy of payload."""
    order = upload_order()
    pos = {wi: i for i, wi in enumerate(order)}
    out = bytearray(payload)
    for k, c in enumerate(pal):
        i = pos[word32(k & 7, k >> 3)]
        out[4 * i:4 * i + 4] = bytes(c)
    for y in range(16):
        for x in range(16):
            n = (1 << 9) + CT4[y][x]
            i = pos[n >> 3]
            wd = int.from_bytes(out[4 * i:4 * i + 4], "little")
            sh = 4 * (n & 7)
            wd = (wd & ~(15 << sh)) | (px[y][x] << sh)
            out[4 * i:4 * i + 4] = wd.to_bytes(4, "little")
    return bytes(out)
