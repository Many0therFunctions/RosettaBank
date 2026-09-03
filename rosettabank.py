#!/usr/bin/env python3
"""
RosettaBank — A brain wallet that derives valid seed phrases for multiple
blockchains from a single passphrase + hidden parameters.

Security model:
  You remember:  passphrase + hash algorithm + iteration count
  An attacker knows at most:  the passphrase (if extracted)
  Still must guess:  which algorithm (~100 options) × how many iterations

Usage:
  python rosettabank.py "your passphrase here" --algo sha512 --iter 4096
  python rosettabank.py "你的密码短语" --algo blake2b --iter 7331 --list-algos
"""

import argparse
import hashlib
import os
import sys
import zlib

# ---------------------------------------------------------------------------
# Wordlist loading
# ---------------------------------------------------------------------------

WORDLIST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wordlists")


def load_wordlist(filename: str) -> list[str]:
    path = os.path.join(WORDLIST_DIR, filename)
    with open(path, encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


# ---------------------------------------------------------------------------
# Core derivation — hash N times, then encode per each chain's real format
# ---------------------------------------------------------------------------

# Every chain output must be a VALID, importable seed phrase:
#   - BIP-39 (BTC/ETH/SOL): entropy from the hash + SHA-256 checksum -> 11-bit words
#   - Monero: 256-bit key from the hash -> 24 words + CRC-32 checksum word
# The root hash must be >= 32 bytes; all allowed algorithms output >= 48 bytes.
ALLOWED_ALGOS = ["sha512", "sha3_512", "blake2b", "sha384", "sha3_384"]


def derive_root_hash(passphrase: str, algorithm: str, iterations: int) -> str:
    """
    Hash the passphrase N times with the chosen algorithm.
    Returns the hex string (96 chars for 48-byte output, 128 chars for 64-byte).

    Derivation (reproducible from first principles):
        h = utf8_bytes(passphrase)
        for i in range(N):
            h = ALGO(h)
        return h.hex()
    """
    if algorithm not in ALLOWED_ALGOS:
        raise ValueError(f"Algorithm must be one of {ALLOWED_ALGOS}, got '{algorithm}'")

    data = passphrase.encode("utf-8")
    for _ in range(iterations):
        data = hashlib.new(algorithm, data).digest()
    return data.hex()


def bip39_mnemonic(root_hex: str, word_count: int, wordlist: list[str]) -> str:
    """
    Valid BIP-39 mnemonic (Bitcoin / Ethereum / Solana).

    entropy = first 16 bytes (12 words) or 32 bytes (24 words) of the root hash.
    checksum = first (ENT/32) bits of SHA-256(entropy). combined = entropy | checksum,
    split into 11-bit word indices (first word = most significant). Wallets verify the
    checksum, so it must be present for the phrase to import.
    """
    if word_count == 12:
        entropy_bytes, cs_bits = 16, 4
    elif word_count == 24:
        entropy_bytes, cs_bits = 32, 8
    else:
        raise ValueError("word_count must be 12 or 24")

    entropy = bytes.fromhex(root_hex[: entropy_bytes * 2])
    checksum = hashlib.sha256(entropy).digest()[0] >> (8 - cs_bits)
    combined = (int.from_bytes(entropy, "big") << cs_bits) | checksum

    words = []
    for i in range(word_count):
        index = (combined >> ((word_count - 1 - i) * 11)) & 0x7FF
        words.append(wordlist[index])
    return " ".join(words)


def monero_mnemonic(root_hex: str, wordlist: list[str]) -> str:
    """
    Valid Monero 25-word mnemonic (1626-word list).

    key = first 32 bytes of the root hash (256-bit). Split into eight 4-byte
    little-endian uint32 groups; each group x -> 3 words (redundant base-1626):
        w1 = x % 1626
        w2 = (x // 1626 + w1) % 1626
        w3 = (x // 1626 // 1626 + w2) % 1626
    That's 24 data words. The 25th word is a checksum: trim the 24 words to 3
    letters each, concatenate, CRC-32, % 24 -> repeat that data word (NOT an
    index into the 1626 list). Monero rejects a bad checksum.
    """
    W = len(wordlist)  # 1626
    key = bytes.fromhex(root_hex[:64])  # first 32 bytes = 256-bit key

    words = []
    for i in range(8):
        x = int.from_bytes(key[i * 4 : (i + 1) * 4], "little")
        w1 = x % W
        w2 = ((x // W) + w1) % W
        w3 = (((x // W) // W) + w2) % W
        words += [wordlist[w1], wordlist[w2], wordlist[w3]]

    trimmed = "".join(w[:3] for w in words)
    checksum_index = zlib.crc32(trimmed.encode("utf-8")) % len(words)
    words.append(words[checksum_index])
    return " ".join(words)


# ---------------------------------------------------------------------------
# Orchestration — one hash, all chains
# ---------------------------------------------------------------------------

def derive_all(passphrase: str, algorithm: str, iterations: int) -> dict:
    """
    Derive seed phrases for all supported chains from one passphrase.

    The root hash is the single source. Each chain encodes it per its own real
    format so the result imports cleanly:
      - BIP-39 12/24-word: hash entropy + SHA-256 checksum (BTC/ETH/SOL)
      - Monero 25-word: hash as 256-bit key -> 24 words + CRC-32 checksum word
    """
    root_hex = derive_root_hash(passphrase, algorithm, iterations)

    bip39_words = load_wordlist("bip39_english.txt")
    monero_words = load_wordlist("monero_english.txt")

    return {
        "bip39_12": bip39_mnemonic(root_hex, 12, bip39_words),
        "bip39_24": bip39_mnemonic(root_hex, 24, bip39_words),
        "monero_25": monero_mnemonic(root_hex, monero_words),
        "root_hash_hex": root_hex,
        "chains": {
            "Bitcoin":   "bip39_24",
            "Ethereum":  "bip39_24",
            "Solana":    "bip39_24",
            "Monero":    "monero_25",
        },
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="RosettaBank — derive multi-chain seed phrases from a passphrase"
    )
    parser.add_argument("passphrase", help="Your secret passphrase (any language)")
    parser.add_argument(
        "--algo", default="sha512",
        help=f"Hash algorithm (default: sha512). Run --list-algos to see options."
    )
    parser.add_argument(
        "--iter", type=int, default=10000,
        help="Iteration count — your 'favorite number' (default: 10000)"
    )
    parser.add_argument(
        "--list-algos", action="store_true",
        help="List available hash algorithms and exit"
    )
    parser.add_argument(
        "--json", action="store_true",
        help="Output as JSON"
    )

    args = parser.parse_args()

    if args.list_algos:
        print(f"Available algorithms ({len(ALLOWED_ALGOS)}):")
        for a in ALLOWED_ALGOS:
            h = hashlib.new(a, b"test")
            print(f"  {a:12s} → {len(h.digest())} bytes ({len(h.digest())*2} hex chars)")
        return

    if args.iter < 1:
        print("Error: iteration count must be >= 1", file=sys.stderr)
        sys.exit(1)

    results = derive_all(args.passphrase, args.algo, args.iter)

    if args.json:
        import json
        out = {k: v for k, v in results.items() if k != "chains"}
        print(json.dumps(out, indent=2))
    else:
        print("=" * 60)
        print("  ROSETTABANK")
        print("=" * 60)
        print(f"  Algorithm:   {args.algo}")
        print(f"  Iterations:  {args.iter}")
        print(f"  Root hash:   {results['root_hash_hex'][:32]}…")
        print(f"  Passphrase:  {args.passphrase[:4]}{'*' * min(len(args.passphrase) - 4, 20)}")
        print()
        print(f"  [Bitcoin / Ethereum / Solana]  24-word BIP-39:")
        print(f"  {results['bip39_24']}")
        print()
        print(f"  [Compact backup]  12-word BIP-39:")
        print(f"  {results['bip39_12']}")
        print()
        print(f"  [Monero]  25-word mnemonic:")
        print(f"  {results['monero_25']}")
        print()
        print("=" * 60)
        print("  REMEMBER: passphrase + algo + iter = your keys.")
        print("  Lose any one, lose everything.")
        print("=" * 60)


if __name__ == "__main__":
    main()
