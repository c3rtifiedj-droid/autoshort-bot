"""Measure the unchanged canonical master prompt with CogVideoX's real tokenizer.

Downloads only tokenizer assets (not video model weights) when run in CI.
The check reports incompatibility without failing unrelated repository tests.
"""
from __future__ import annotations

from scripts.cogvideox_prompt_preflight import (
    COGVIDEOX_2B_PROMPT_TOKEN_LIMIT,
    count_prompt_tokens,
)
from scripts.compose_video_prompts import load_master_prompt


def main() -> int:
    try:
        from transformers import T5Tokenizer
    except ImportError as exc:
        raise SystemExit(
            "Install the tokenizer-only dependencies: pip install transformers sentencepiece"
        ) from exc

    tokenizer = T5Tokenizer.from_pretrained(
        "zai-org/CogVideoX-2b",
        subfolder="tokenizer",
    )
    prompt = load_master_prompt()
    token_count = count_prompt_tokens(prompt, tokenizer)
    remaining = COGVIDEOX_2B_PROMPT_TOKEN_LIMIT - token_count

    print(f"Canonical master prompt tokens: {token_count}")
    print(f"CogVideoX-2B prompt limit: {COGVIDEOX_2B_PROMPT_TOKEN_LIMIT}")
    print(f"Remaining tokens for story-specific scene data: {remaining}")
    if remaining < 0:
        print("RESULT: INCOMPATIBLE — fixed master prompt alone exceeds the model limit.")
    elif remaining == 0:
        print("RESULT: NO ROOM — fixed master prompt leaves no room for story data.")
    else:
        print("RESULT: MASTER PROMPT FITS — story-specific data must also fit the remaining budget.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
