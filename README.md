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
passphrase → hash(algo, N times) → hex string (root hash, >= 32 bytes)
                                          │
          ┌───────────────────────────────┴───────────────────────────────┐
          ▼                                                               ▼
  first 16 / 32 bytes as entropy                          first 32 bytes as a 256-bit key
          │                                                               │
   + SHA-256 checksum bits                                8 x 4-byte groups -> 24 words
   -> 11-bit word indices                                   + CRC-32 checksum word
          │                                                               │
          ▼                                                               ▼
  12 / 24-word BIP-39 (BTC/ETH/SOL)                       25-word Monero
```

### Why a checksum?

A seed phrase is **not** "any N words." Wallets validate a checksum built into the phrase and
**reject it if it doesn't match**. So we produce a valid one — the checksum is deterministic
math on the root hash, nothing extra to remember:

- **BIP-39** (Bitcoin / Ethereum / Solana, 2048-word list):
  - 12 words = 128-bit entropy + **4-bit** checksum; 24 words = 256-bit entropy + **8-bit** checksum.
  - entropy = the first 16 / 32 bytes of the root hash.
  - checksum = first `ENT/32` bits of `SHA-256(entropy)`, appended to the end.
  - the combined bits are split into 11-bit groups → one word each.
  - The same phrase works on all three chains; each wallet just derives a different BIP-44 path
    (BTC `m/44'/0'/…`, ETH `m/44'/60'/…`, SOL `m/44'/501'/…`).

- **Monero** (1626-word list, 25 words = 24 data + 1 checksum):
  - key = first 32 bytes of the root hash (256-bit).
  - split into eight 4-byte little-endian groups; each 32-bit group `x` → 3 words:
    `w1 = x % 1626`, `w2 = (x//1626 + w1) % 1626`, `w3 = (x//1626//1626 + w2) % 1626`.
  - the 25th word is a checksum: trim the 24 words to 3 letters each, concatenate,
    **CRC-32**, `% 24` → repeat that data word (not a lookup into the 1626 list).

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

Available algorithms (all output >= 32 bytes, enough for both BIP-39 entropy and the Monero key):

| Algorithm | Output | Hex chars |
|-----------|--------|-----------|
| `sha512` | 64 bytes | 128 |
| `sha3_512` | 64 bytes | 128 |
| `blake2b` | 64 bytes | 128 |
| `sha384` | 48 bytes | 96 |
| `sha3_384` | 48 bytes | 96 |

**Why these algorithms?** BIP-39 24-word needs 32 bytes of entropy and Monero needs a 32-byte key,
so the root hash must be at least 32 bytes (64 hex chars). Every algorithm in the list outputs 48+
bytes, so there's always enough. Anything shorter (e.g. SHA-256 = 32 bytes) is exactly the minimum
and left out to keep a margin.

**Why no extension/rehash step?** If a hash output were too short, we'd have to rehash and
concatenate to pad it — a custom convention that makes the derivation harder to verify
independently. By restricting to algorithms that natively output enough bytes, the derivation stays:
*hash N times, take the hex string, encode it per each chain's standard.* No hidden steps.
Reproducible from first principles by anyone with the specs.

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
