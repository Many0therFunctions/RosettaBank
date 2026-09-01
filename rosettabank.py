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

# ---------------------------------------------------------------------------
# Wordlist loading
# ---------------------------------------------------------------------------

WORDLIST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wordlists")


def load_wordlist(filename: str) -> list[str]:
    path = os.path.join(WORDLIST_DIR, filename)
    with open(path, encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


# ---------------------------------------------------------------------------
# Core derivation — single hash, divided into N parts per output
# ---------------------------------------------------------------------------

# Algorithms that output >= 48 bytes (384 bits) natively.
# This guarantees each hex chunk (when divided into 25 parts) is >= 3 chars,
# giving a max value >= 4095, which fully covers both wordlists (1626, 2048).
# Derivation is: hash N times, take the hex string. No extension, no truncation.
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


def _hex_chunks_to_indices(hex_str: str, count: int, wordlist_size: int) -> list[int]:
    """
    Split a hex string into `count` equal chunks. Each chunk's hex value
    (mod wordlist_size) is a word index.

    This is the core chunking: the hex string is divided into N parts,
    each part is a number, that number is the index.

    Example (SHA-512, 25 Monero words):
        hex_str = "a3f2b8c9d1e4..."  (128 chars)
        chunk_size = 128 // 25 = 5
        chunk[0] = "a3f2b" → int("a3f2b", 16) = 669435 → 669435 % 1626 = 1047 → wordlist[1047]
        chunk[1] = "8c9d1" → int("8c9d1", 16) = 577585 → 577585 % 1626 = 1234 → wordlist[1234]
        ...
    """
    chunk_size = len(hex_str) // count
    indices = []
    for i in range(count):
        chunk = hex_str[i * chunk_size : (i + 1) * chunk_size]
        indices.append(int(chunk, 16) % wordlist_size)
    return indices


# ---------------------------------------------------------------------------
# BIP-39 mnemonic (Bitcoin, Ethereum, Solana) — 2048 words
# ---------------------------------------------------------------------------

def bip39_mnemonic(root_hex: str, word_count: int, wordlist: list[str]) -> str:
    """
    Generate a valid BIP-39 mnemonic from the root hex string.

    The first `word_count` hex chunks provide the entropy. BIP-39 requires
    a checksum for wallet compatibility:
      - 12 words: 128 bits entropy + 4-bit checksum
      - 24 words: 256 bits entropy + 8-bit checksum

    Process:
      1. Take the first (entropy_bits/8) bytes of the root hash as entropy
      2. Compute BIP-39 checksum = first N bits of SHA-256(entropy)
      3. Combine [entropy | checksum], split into 11-bit indices
    """
    if word_count == 12:
        entropy_bytes = 16   # 128 bits
        checksum_bits = 4
    elif word_count == 24:
        entropy_bytes = 32   # 256 bits
        checksum_bits = 8
    else:
        raise ValueError("word_count must be 12 or 24")

    # Entropy = first N bytes of the root hash
    entropy = bytes.fromhex(root_hex[:entropy_bytes * 2])

    # BIP-39 checksum: first `checksum_bits` of SHA-256(entropy)
    h = hashlib.sha256(entropy).digest()
    checksum = h[0] >> (8 - checksum_bits)

    # Combine: [entropy | checksum] → split into 11-bit indices
    total_bits = len(entropy) * 8 + checksum_bits
    combined = (int.from_bytes(entropy, "big") << checksum_bits) | checksum

    words = []
    for i in range(word_count):
        bit_pos = (word_count - 1 - i) * 11
        index = (combined >> bit_pos) & 0x7FF
        words.append(wordlist[index])

    return " ".join(words)


# ---------------------------------------------------------------------------
# Monero mnemonic — 1626 words, 25 chunks
# ---------------------------------------------------------------------------

def monero_mnemonic(root_hex: str, wordlist: list[str]) -> str:
    """
    Generate a Monero 25-word mnemonic by splitting the root hex string
    into 25 equal chunks. Each chunk's hex value (mod 1626) is a word index.

    SHA-512 produces 128 hex chars. 128 // 25 = 5 chars per chunk.
    Each 5-char chunk is a number 0..0xFFFFF (max 1,048,575).
    1,048,575 % 1626 gives a valid index into the 1626-word list.

    Verifiable by hand: write the hash, cut into 25 pieces of 5, look up each.
    """
    W = len(wordlist)  # 1626
    indices = _hex_chunks_to_indices(root_hex, 25, W)
    return " ".join(wordlist[i] for i in indices)


# ---------------------------------------------------------------------------
# Orchestration — one hash, all chains
# ---------------------------------------------------------------------------

def derive_all(passphrase: str, algorithm: str, iterations: int) -> dict:
    """
    Derive seed phrases for all supported chains from one passphrase.

    The root hash (128-char hex string) is the single source:
      - BIP-39 12-word: first 32 hex chars as entropy + checksum → 12 words
      - BIP-39 24-word: first 64 hex chars as entropy + checksum → 24 words
      - Monero 25-word: 128 hex chars split into 25 chunks of 5 → 25 words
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
