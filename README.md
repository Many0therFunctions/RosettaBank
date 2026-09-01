# RosettaBank

This is for all you normies out there.

And why do we need normies? Cuz normies keep things legal. Normies stop things from being banned. We gotta celebrate our normies and make life easier for them if we want them hopping on this independence bandwagon.

Financial sovereignty shouldn't require a physics degree or a paranoid bunker. You should be able to hold your own wealth in a form that no server can freeze, no subpoena can read, and no "systemic risk" can quietly reprice to zero while you sleep. All you need is your mind and a little math.

That said — the people who control the levers of money have always been creative about dealing with those who try to print their own. Oh, I hope nothing bad happens like… was it Gaddafi or whoever it was who tried to do right by their people with an independent currency and got… *demonized*… and then *taken out* by the bankers? History is full of those footnotes. We'll just be the quiet kind. The boring kind. The kind who remember a passphrase and go about their day.

---

## What It Does

RosettaBank takes **one passphrase you remember** and deterministically derives valid seed phrases for **Bitcoin, Ethereum, Solana, and Monero** — all from the same root hash.

No paper. No metal. No seed phrase written on a sticker on your laptop. Just:

1. A passphrase (any language, any script, make it long)
2. A hash algorithm (your "favorite" one from the list)
3. An iteration count (your "favorite number")

Lose your mind, lose your coins. Lose any one of the three parameters, lose your coins. But as long as you're breathing and remembering, your wealth is as unloseable as a memory.

---

## How It Works

### The Derivation

```
passphrase → hash(algo, N times) → 128-char hex string (root hash)
                                              │
                     ┌────────────────────────┼────────────────────────┐
                     ▼                        ▼                        ▼
             first 32 hex chars         first 64 hex chars       all 128 hex chars
             (16 bytes = entropy)      (32 bytes = entropy)     split into 25 × 5 chars
                     │                        │                        │
                     ▼                        ▼                        ▼
             12-word BIP-39           24-word BIP-39            25-word Monero
             (compact backup)        (BTC/ETH/SOL)              (Monero)
```

### The Chunking (How the Hex String Becomes Words)

The root hash is a **128-character hex string** (64 bytes from SHA-512/SHA3-512/BLAKE2b).
All outputs derive from this single string. The core operation is:

> **Split the hex string into N equal chunks. Each chunk is a hex number.
> If the chunk's max value exceeds the wordlist size, mod it. The result is the word index.**

**Monero (25 words from 1626-word list):**

- 128 hex chars ÷ 25 words = **5 hex chars per chunk** (125 used, 3 leftover)
- Each 5-char chunk is a number from 0 to `0xFFFFF` (1,048,575)
- 1,048,575 > 1626, so: `index = int(chunk, 16) % 1626`
- Verifiable by hand: write the hash, cut into 25 pieces of 5, look up each number

**BIP-39 (12 or 24 words from 2048-word list):**

- The 2048-word list means each index is exactly **11 bits** (2¹¹ = 2048)
- An 11-bit number has max value 2047, which is exactly the wordlist size − 1
- **No mod needed** — the chunk is already a valid index by construction
- BIP-39 wallet software requires a checksum, so:
  - 12 words: first 16 bytes of hash = entropy → append 4-bit SHA-256 checksum → 132 bits → 12 × 11-bit indices
  - 24 words: first 32 bytes of hash = entropy → append 8-bit SHA-256 checksum → 264 bits → 24 × 11-bit indices

### The Mod Convention

| Condition | Action |
|-----------|--------|
| Chunk max value **≥** wordlist size | `index = chunk_value % wordlist_size` |
| Chunk max value **=** wordlist size − 1 | `index = chunk_value` (already in range) |

This is why BIP-39 needs no mod (11 bits → max 2047 = 2048 − 1) but Monero does (20 bits → max 1,048,575 > 1626).

### Why It's Harder to Brute-Force

A standard brain wallet is: *guess the phrase* → SHA-256 → done. One fixed algorithm, one iteration. An attacker just needs to guess your phrase.

RosettaBank adds two hidden parameters:

| Layer | Search space |
|-------|-------------|
| Passphrase (20+ chars, mixed language) | 80–120+ bits |
| Hash algorithm (5 options) | ~2.3 bits |
| Iteration count (1–99,999,999) | ~27 bits |

An attacker who extracts your passphrase (say, from a seizure) still has to guess **which algorithm** and **how many iterations** you picked. That's 30+ extra bits of search space they don't have.

---

## Installation

```bash
git clone https://github.com/your-username/RosettaBank.git
cd RosettaBank
pip install -r requirements.txt
```

Requires Python 3.10+.

## Usage

### GUI (recommended)

```bash
python rosettabank_gui.py
```

1. Type your passphrase
2. Pick a hash algorithm from the dropdown
3. Set your iteration count
4. Click **Derive Seed Phrases**
5. Copy the output into your wallet of choice

### CLI

```bash
# Generate all seed phrases
python rosettabank.py "your long passphrase here" --algo sha512 --iter 4096

# List available hash algorithms
python rosettabank.py "anything" --list-algos

# JSON output (for scripting)
python rosettabank.py "passphrase" --algo blake2b --iter 7331 --json
```

---

## Choosing Your Parameters

### Passphrase

This is 90% of your security. Make it:
- **Long** (20+ characters minimum)
- **Mixed language** if possible (English + Chinese, Spanish + Japanese, etc.)
- **Non-dictionary** (not a quote, not a song lyric, not "password123")
- Something you can recall in 2045 after 20 years of not thinking about it

Good: `The seventh window of the old library faced east and the light hit the dust at four`
Better: `第七扇窗面向东面图书馆旧光在四点照进灰尘 the light hit dust at four`
Bad: `ilovecrypto2024`

### Algorithm

Pick any from the list. The "security" here isn't cryptographic strength (they're all fine) — it's that **you chose one and nobody else knows which**. Pick one that feels right.

Available algorithms (all output ≥ 384 bits natively):

| Algorithm | Output | Hex chars | Chunk size (÷25) | Max value per chunk |
|-----------|--------|-----------|-------------------|---------------------|
| `sha512` | 64 bytes | 128 | 5 | 1,048,575 |
| `sha3_512` | 64 bytes | 128 | 5 | 1,048,575 |
| `blake2b` | 64 bytes | 128 | 5 | 1,048,575 |
| `sha384` | 48 bytes | 96 | 3 | 4,095 |
| `sha3_384` | 48 bytes | 96 | 3 | 4,095 |

**Why only 384+ bit algorithms?** The hex string is split into 25 equal chunks for Monero. Each chunk must be large enough to cover the full 1626-word list. The minimum is 3 hex chars per chunk (max value 4095 ≥ 1626). That requires at least 75 hex chars = 38 bytes of hash output. In practice, we require 48 bytes (96 hex chars) so the division is clean. Anything shorter (SHA-256 = 64 hex → 2-char chunks → max 255) would only use a fraction of the wordlist, producing degenerate seed phrases.

**Why no extension/rehash step?** If the hash output were shorter than needed, we'd have to rehash and concatenate to pad it — a custom convention that makes the derivation harder to verify independently. By restricting to algorithms that natively output enough bytes, the derivation stays: *hash N times, take the hex string, split it.* No hidden steps. Reproducible from first principles by anyone with a calculator.

### Iteration Count

Your "favorite number." Avoid:
- 1, 2, 7, 42 (too obvious)
- Round numbers like 100, 1000 (slightly more guessable)

Pick something like 4096, 7331, 13377, or whatever number has personal meaning to you. The higher it is, the more it slows down an attacker who *does* know your passphrase and algorithm but is guessing iterations.

---

## Wordlist Sources

| Chain | Wordlist | Source |
|-------|----------|--------|
| Bitcoin, Ethereum, Solana | BIP-39 English (2048 words) | [bitcoin/bips](https://github.com/bitcoin/bips/blob/master/bip-0039/english.txt) |
| Monero | Monero English (1626 words) | [monero-project/monero](https://github.com/monero-project/monero/blob/master/src/mnemonics/english.h) |

Both are vendored in `wordlists/` — no network calls at runtime.

---

## Security Notes

- **This is a brain wallet.** The security is only as strong as your ability to remember (and your adversary's inability to guess) your three parameters.
- **No server, no network, no telemetry.** The entire derivation happens locally in ~50 lines of Python.
- **Deterministic.** Same inputs always produce the same outputs. No randomness, no keys to "lose" — just math.
- **If you forget your iteration count, you're done.** There is no recovery. No support email. No "did you try resetting your password?" Just you and the math.
- **Test with small amounts first.** Derive your phrases, import them into a wallet, send a small transaction to confirm everything works before moving meaningful value.

---

## Project Structure

```
RosettaBank/
├── rosettabank.py           # Core derivation logic + CLI
├── rosettabank_gui.py       # PySide6 GUI
├── requirements.txt         # PySide6
├── wordlists/
│   ├── bip39_english.txt    # 2048 words (BTC/ETH/SOL)
│   └── monero_english.txt   # 1626 words (Monero)
└── README.md
```

---

## License

MIT. Take it, modify it, build your own labyrinth. Just don't lose your passphrase.
