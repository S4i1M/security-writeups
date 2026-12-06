# picoCTF 2023 — MSB (Forensics, Medium): when LSB is clean, look at the *other* end of the byte

**TL;DR** — The challenge says the image "passes LSB statistical analysis." That's
the hint: the payload isn't in the *least* significant bit, it's in the **most**
significant bit. Extract bit 7 of every RGB channel, pack the bits into bytes,
and the flag falls out of the raw stream.

**Flag:** `academy{15_y0ur_que57_qu1x071c_0r_h3r01c_b1d09d5b}`

**Tools:** `zsteg`, Python + Pillow + NumPy, `strings`
**Time:** ~20 minutes once you stop looking at the LSB

---

## The challenge

> *"This image passes LSB statistical analysis, but we can't help but think there
> must be something to the visual artifacts present in this image…"*

You get a single PNG — a Japanese ukiyo-e print of a ninja and Prince Genji. No
password, no archive, no second file. Everything is inside the pixels.

## Step 1 — Recon before you write code

The reflex for "hidden data in an image" is `zsteg`, and it's the right first
move:

```bash
zsteg -a Ninja-and-Prince-Genji-Ukiyoe-Utagawa-Kunisada.flag.png
```

That prints hundreds of candidate bit-planes. Most are noise — the giveaway of
a false positive is output like `["U" repeated 8 times]` or `"RRRRR2\tV\`"`,
which is just the image's own structure leaking through. **Nothing in the LSB
channels produced readable text.**

I also checked for appended files by scanning the raw bytes for magic numbers:

```python
signatures = {
    "ZIP":  bytes.fromhex("504b0304"),
    "GZIP": bytes.fromhex("1f8b"),
    "PNG":  bytes.fromhex("89504e47"),
    "7ZIP": bytes.fromhex("377abcaf271c"),
    "ZLIB": bytes.fromhex("789c"),
    "XZ":   bytes.fromhex("fd377a585a00"),
}
for name, sig in signatures.items():
    print(name, [i for i in range(len(d)) if d.startswith(sig, i)][:10])
```

`ZLIB` matched at ten offsets — all false positives (`78 9c` is an extremely
common byte pair in compressed image data). `GZIP` matched twice, also noise.
**No appended archive.** The data really is in the bit planes.

## Step 2 — Read the hint literally

The description contains the entire solution, if you read it carefully:

- *"passes LSB statistical analysis"* → **the LSB is clean, stop looking there**
- *"visual artifacts"* → the hidden data changes how the image *looks*, at a
  level the eye barely registers

Which bit changes an image most while staying nearly invisible? The **most
significant bit** of each colour channel. Flipping bit 7 shifts a channel by
half its range — a real, visible change — but spread across an image with fine
detail, it reads as texture, not as corruption. LSB flipping, by contrast, is
statistically detectable; MSB flipping is not.

## Step 3 — Extract the MSB plane

```python
from PIL import Image
import numpy as np

img = Image.open(
    "Ninja-and-Prince-Genji-Ukiyoe-Utagawa-Kunisada.flag.png"
).convert("RGB")

pixels = np.array(img)

# Keep only bit 7 (the most significant bit) of every channel
msb = (pixels >> 7) & 1

# Flatten R,G,B,R,G,B... into one long bitstream
bits = msb.flatten()

# Pack 8 bits into each byte
data = np.packbits(bits)

with open("msb_output.bin", "wb") as f:
    f.write(data)

print("Extracted", len(data), "bytes")
# Extracted 604125 bytes
```

Two lines carry the whole idea: `>> 7` shifts the MSB down into bit 0, `& 1`
masks everything else away. `np.packbits` then reassembles those single bits
into bytes — which is how the data was written in the first place.

## Step 4 — The reveal

```bash
strings -a msb_output.bin | grep -oE 'academy\{[^}]+}'
```

```
academy{15_y0ur_que57_qu1x071c_0r_h3r01c_b1d09d5b}
```

Read it as leetspeak: **"is your quest quixotic or heroic"** — a fitting line
for a challenge about looking somewhere nobody else does.

## Why this works

Steganography hides data by changing something a human won't notice. There are
two ends of the byte to choose from, and they fail in opposite ways:

| Plane | Statistical detectability | Visual detectability |
|---|---|---|
| **LSB** (bit 0) | High — classic steganalysis catches it | None |
| **MSB** (bit 7) | **Low** — looks like ordinary image noise | Slight, only in fine detail |

The challenge deliberately inverts the usual assumption. Everyone is trained to
run `zsteg` and read the LSB output; the payload is at the other end, where
nobody looks. The "visual artifacts" line is the nudge — and rendering the MSB
plane as a black-and-white image (multiply by 255) makes the hidden layer
visible to the eye, which is the intended "aha".

## What I'd do next time

A repeatable order for "hidden data in an image":

1. `file`, `exiftool`, `strings` — metadata and plain text first
2. Magic-byte scan for appended ZIP/GZIP/PNG
3. `zsteg -a` — read the output, don't drown in it
4. **If LSB is clean → try MSB** (this challenge)
5. Bit-plane render: draw each bit plane as an image and *look* at it
6. Channel order matters — try RGB, BGR, and per-channel separately
7. Then the harder families: palette order, alpha channel, DCT/JPEG coefficients

## Takeaways

- **The description is part of the challenge.** "Passes LSB analysis" is not
  flavour text; it's telling you where *not* to look.
- **False positives are the norm.** Ten `ZLIB` hits and two `GZIP` hits meant
  nothing. `78 9c` appears by chance constantly.
- **Bit shifts beat tools.** `>> 7 & 1` solved in two lines what `zsteg -a`
  buried in noise — knowing the primitive is faster than knowing the tool.
- **Steganography is about assumptions.** The whole challenge is "you assumed
  the least significant bit; it was the most significant one."

---

*Challenge: picoCTF 2023 — MSB (Forensics, Medium) by LT 'syreal' Jones.
Solved on the Cylab Academy mirror.*
