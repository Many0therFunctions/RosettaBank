# RosettaBank — Dev Notes

Brain wallet: derive **valid, wallet-compatible** seed phrases from
`passphrase + hash_algo + iteration_count`.

This file is the working reference. Everything below is confirmed from upstream
source, so implementation is mechanical — no need to re-research.

## Status (2026-09-03)
- [x] Researched + confirmed all four formats (BIP-39, Monero, ETH, SOL)
- [x] Wallet-compatible derivations implemented (BIP-39 checksum + Monero 24+1 CRC-32)
- [x] Verified: BIP-39 official all-zero test vectors PASS; Monero round-trip + checksum PASS
- [x] Verified: Monero `monero_mnemonic` matches 5 independent published key↔words vectors (see below)
- [x] README updated
- [x] **CLOSED:** Monero cross-checked against real-world vectors — found + fixed a checksum bug

## Resolved investigation (2026-09-03)

**Goal (met):** confirm `monero_mnemonic` matches real Monero exactly using an *external*
key↔words pair — not just our own round-trip.

**Vector source:** `howardwu/wagyu` → `monero/src/mnemonic.rs`, an independent Rust impl with
5 hardcoded English `(32-byte seed, 25-word phrase)` test vectors. Cross-referenced against the
authoritative C++ `monero-project/monero` → `src/mnemonics/electrum-words.cpp`.

**BUG FOUND + FIXED:** our 24 data words were correct, but the 25th checksum word was wrong.
The old code did `wordlist[crc32 % 1626]` (an arbitrary word from the list). The real Monero
checksum **repeats one of the 24 data words**: `data_words[crc32 % 24]`. Confirmed three ways —
the C++ source (`create_checksum_index` returns `checksum % word_list.size()` where the arg is
the 24-word store; `bytes_to_words` appends `words_store[that_index]`), the wagyu impl
(`phrase[digest.sum32() % phrase.len()]`), and all 5 vectors (word #25 is always a repeat of an
earlier word). After the fix, all 5 vectors PASS end-to-end.

**Verify anytime (from a neutral cwd, e.g. /tmp):**
```python
import sys; sys.path.insert(0, "<repo>")
import rosettabank as rb
wl = rb.load_wordlist("monero_english.txt")
seed = "82a13b87b69555ba976601302e2498aed4875185c87b9133bf8d214f16e9eb0b"
assert rb.monero_mnemonic(seed, wl) == (
  "reruns today hookup itself thorn nirvana symptoms jukebox patio unquoted sushi long "
  "diode digit rewind hacksaw obvious soothe nightly return agile hobby algebra awesome nirvana")
```

**Decode formula (words → key), W=1626, little-endian** (unchanged, data words only):
```python
for i in range(8):
    w1, w2, w3 = idx[words[3*i]], idx[words[3*i+1]], idx[words[3*i+2]]
    x = w1 + W*(((W-w1)+w2)%W) + W*W*(((W-w2)+w3)%W)
    assert x % W == w1
    key += x.to_bytes(4, "little")
```
Checksum check: `words[24] == words[zlib.crc32(''.join(w[:3] for w in words[:24]).encode()) % 24]`.

## Confirmed formats

### BIP-39  (Bitcoin / Ethereum / Solana)  — 2048-word list
Source: `bitcoin/bips` → `bip-0039.mediawiki`
- ENT bits: **128** (12 words) or **256** (24 words).
- checksum = first `ENT/32` bits of `SHA-256(entropy)` → **4 bits** (12w) / **8 bits** (24w).
- `combined = entropy_bits || checksum_bits` (total = `ENT + ENT/32` = 11 × MS bits).
- Split `combined` into MS groups of **11 bits** (MS = 12 or 24). Each value = word index.
- First word = most-significant 11 bits.
- Wallets REJECT an invalid checksum. Spec: *"software must compute a checksum for the
  mnemonic sentence … and issue a warning if it is invalid."*

### Ethereum  — standard BIP-39
- BIP-44 coin type **60**, path `m/44'/60'/0'/0/0`. Derivation path is the **wallet's** job.
- Our BIP-39 output (12/24) is used directly; no extra checksum beyond BIP-39's.

### Solana  — standard BIP-39
- BIP-44 coin type **501**, path `m/44'/501'/0'/0'`. Derivation path is the **wallet's** job.
- Same BIP-39 output as BTC/ETH.

> **BTC, ETH, SOL all share ONE BIP-39 mnemonic.** Only the downstream HD path differs,
> and each wallet applies its own path at import. So one BIP-39 implementation covers all three.

### Monero  — 1626-word list, 25 words = 24 data + 1 checksum
Source: `monero-project/monero` → `src/mnemonics/electrum-words.cpp` + `tests/unit_tests/mnemonics.cpp`
Word list: `src/mnemonics/english.h` (1626 words, `NWORDS=1626`, English `unique_prefix_length=3`).
- key = **256-bit (32 bytes)**. For us: **first 32 bytes of the root hash**.
- Split key into **8 groups of 4 bytes**, read each as **uint32 LITTLE-endian** (`x`, 0..2^32-1).
- Each `x` → 3 words (redundant base-1626), `W=1626`:
    ```
    w1 = x % W
    w2 = ((x // W) + w1) % W
    w3 = (((x // W) // W) + w2) % W
    ```
  → 8 × 3 = **24 data words**.
- **Checksum word (25th):**
    ```
    trimmed = "".join(word[:3] for word in the_24_data_words)   # 3 chars each
    idx = CRC32(trimmed) % 24
    word25 = the_24_data_words[idx]   # REPEAT one of the 24 data words (not a wordlist lookup)
    ```
- `words_to_bytes` rejects on mismatch: *"Invalid seed: invalid checksum."*
- NOTE: the old/current "25 independent chunks, plain %1626, no checksum" is **NOT** a valid Monero seed.

## Key implementation gotchas
- **Monero CRC-32**: use Python `zlib.crc32(s.encode("utf-8")) & 0xffffffff`.
  `boost::crc_32_type` is the standard IEEE/zlib CRC-32 (poly 0xEDB88320 reflected). Verify vs a test vector.
- **Monero byte order**: LITTLE-endian uint32 per 4-byte group (`SWAP32LE` in the C source).
- **Monero key** = FIRST 32 bytes of root hash (SHA-512/BLAKE2b → 64 bytes, take 32; SHA-384 → 48, take 32).
- **BIP-39 entropy** = FIRST 16 bytes (12w) / 32 bytes (24w) of root hash.
- Root hash must be ≥ 32 bytes for both. All `ALLOWED_ALGOS` output ≥ 48 bytes. Fine.

## Root hash (unchanged)
`rosettabank.derive_root_hash`: hash `utf8(passphrase)` N times with the chosen algo, return hex.
`ALLOWED_ALGOS = [sha512, sha3_512, blake2b, sha384, sha3_384]` (all ≥ 48 bytes / 96 hex).

## Files
- `rosettabank.py`        core + CLI (`derive_all`, `derive_root_hash`, `load_wordlist`, `ALLOWED_ALGOS`)
- `rosettabank_gui.py`    PySide6 GUI — imports `derive_all`, `ALLOWED_ALGOS`; **no change needed**
- `wordlists/bip39_english.txt`   2048 words
- `wordlists/monero_english.txt`  1626 words
- `README.md`             update "How It Works" after implementation

## Next steps (implementation)
1. **BIP-39**: restore checksum logic (existed in original `bip39_mnemonic`, removed in the 3-char-chunk simplification).
   ```python
   entropy = bytes.fromhex(root_hex[:2*entropy_bytes])
   cs = hashlib.sha256(entropy).digest()[0] >> (8 - cs_bits)
   combined = (int.from_bytes(entropy, "big") << cs_bits) | cs
   # then MS-first 11-bit groups: index = (combined >> ((MS-1-i)*11)) & 0x7FF
   ```
2. **Monero**: new `monero_mnemonic(root_hex, wordlist)` using the 24+1 algorithm above.
3. **derive_all**: `bip39_12`/`bip39_24` via BIP-39; `monero_25` via Monero.
4. **Verify**:
   - BIP-39 known vectors:
     - entropy `0x00*16` → `abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about`
     - entropy `0x00*32` → `abandon … art` (24 words, last = "art")
   - Monero: round-trip `words → key → words` + checksum passes; cross-check a real Monero test vector if found.
5. Update README + GUI labels if needed.
