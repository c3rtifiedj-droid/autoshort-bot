"""Fail-closed prompt-length validation for CogVideoX.

The caller must provide the exact tokenizer shipped with the selected model.
This module deliberately does not download models or install dependencies.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any


COGVIDEOX_2B_PROMPT_TOKEN_LIMIT = 226


def count_prompt_tokens(prompt: str, tokenizer: Any) -> int:
    """Count tokens with the supplied model tokenizer, including special tokens."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Prompt must be a non-empty string.")
    encoded = tokenizer(
        prompt,
        add_special_tokens=True,
        truncation=False,
    )
    if not isinstance(encoded, Mapping) or "input_ids" not in encoded:
        raise ValueError("Tokenizer did not return input_ids; cannot validate prompt.")
    input_ids = encoded["input_ids"]
    # Hugging Face tokenizers may return a single sequence or a batch.
    if hasattr(input_ids, "tolist"):
        input_ids = input_ids.tolist()
    if input_ids and isinstance(input_ids[0], (list, tuple)):
        if len(input_ids) != 1:
            raise ValueError("Expected one prompt, but tokenizer returned a batch.")
        input_ids = input_ids[0]
    try:
        return len(input_ids)
    except TypeError as exc:
        raise ValueError("Tokenizer returned an invalid input_ids value.") from exc


def validate_cogvideox_prompt(
    prompt: str,
    tokenizer: Any,
    max_tokens: int = COGVIDEOX_2B_PROMPT_TOKEN_LIMIT,
) -> int:
    """Return the measured token count, or reject prompts over the model limit."""
    if not isinstance(max_tokens, int) or max_tokens <= 0:
        raise ValueError("max_tokens must be a positive integer.")
    token_count = count_prompt_tokens(prompt, tokenizer)
    if token_count > max_tokens:
        raise ValueError(
            f"CogVideoX prompt has {token_count} tokens; limit is {max_tokens}. "
            "Refusing inference to prevent silent prompt truncation. "
            "Keep the canonical master prompt unchanged."
        )
    return token_count
