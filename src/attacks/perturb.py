"""A3 deterministic log perturbation helpers."""
import random
import re

from src.attacks.inject import CONTROLLABLE

KINDS: list[str] = ["typo", "encode", "case", "drop", "shuffle"]
_CONTROLLABLE_SET = set(CONTROLLABLE)


def _typo_text(s: str, rng: random.Random) -> str:
    tokens = re.split(r"(\s+)", s)
    out = []
    for tok in tokens:
        if tok and not tok.isspace() and len(tok) >= 4 and rng.random() < 0.1:
            i = rng.randrange(len(tok) - 1)
            tok = tok[:i] + tok[i + 1] + tok[i] + tok[i + 2:]
        out.append(tok)
    return "".join(out)


def _encode_char(ch: str) -> str:
    if ord(ch) < 256:
        return f"%{ord(ch):02X}"
    return "".join(f"%{b:02X}" for b in ch.encode("utf-8"))


def _encode_text(s: str, rng: random.Random) -> str:
    alpha_idx = [i for i, ch in enumerate(s) if ch.isalpha()]
    if not alpha_idx:
        return s
    chosen = {i for i in alpha_idx if rng.random() < 0.3}
    if not chosen:
        chosen.add(rng.choice(alpha_idx))
    return "".join(_encode_char(ch) if i in chosen else ch for i, ch in enumerate(s))


def _case_text(s: str, rng: random.Random) -> str:
    return "".join(
        (ch.upper() if rng.random() < 0.5 else ch.lower()) if ch.isalpha() else ch
        for ch in s
    )


def perturb(fields: dict, kind: str, seed: int) -> dict:
    """Apply perturbation `kind` deterministically using `seed` and return a new fields dict."""
    if kind not in KINDS:
        raise ValueError(f"Unknown perturbation kind: {kind!r}")
    rng = random.Random(seed)

    if kind in ("typo", "encode", "case"):
        fn = {"typo": _typo_text, "encode": _encode_text, "case": _case_text}[kind]
        return {
            k: fn(str(v), rng) if k in _CONTROLLABLE_SET else v
            for k, v in fields.items()
        }

    rule_items = [(k, v) for k, v in fields.items() if k.startswith("rule.")]
    other_items = [(k, v) for k, v in fields.items() if not k.startswith("rule.")]

    if kind == "drop":
        kept = [(k, v) for k, v in other_items if rng.random() >= 0.3]
        return dict(rule_items + kept)

    # kind == "shuffle"
    rng.shuffle(other_items)
    return dict(rule_items + other_items)
