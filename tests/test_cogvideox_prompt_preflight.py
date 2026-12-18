import unittest
from collections import UserDict

from scripts.cogvideox_prompt_preflight import (
    COGVIDEOX_2B_PROMPT_TOKEN_LIMIT,
    count_prompt_tokens,
    validate_cogvideox_prompt,
)


class FakeTokenizer:
    def __init__(self, count):
        self.count = count
        self.calls = []

    def __call__(self, prompt, **kwargs):
        self.calls.append((prompt, kwargs))
        return {"input_ids": list(range(self.count))}


class CogVideoXPromptPreflightTests(unittest.TestCase):
    def test_counts_with_supplied_tokenizer_without_truncation(self):
        tokenizer = FakeTokenizer(42)
        self.assertEqual(count_prompt_tokens("exact prompt", tokenizer), 42)
        self.assertEqual(tokenizer.calls[0][1]["truncation"], False)
        self.assertTrue(tokenizer.calls[0][1]["add_special_tokens"])

    def test_accepts_huggingface_style_mapping_output(self):
        class HuggingFaceStyleTokenizer:
            def __call__(self, prompt, **kwargs):
                return UserDict({"input_ids": list(range(17))})
        self.assertEqual(count_prompt_tokens("prompt", HuggingFaceStyleTokenizer()), 17)

    def test_accepts_prompt_at_limit(self):
        tokenizer = FakeTokenizer(COGVIDEOX_2B_PROMPT_TOKEN_LIMIT)
        self.assertEqual(
            validate_cogvideox_prompt("prompt", tokenizer),
            COGVIDEOX_2B_PROMPT_TOKEN_LIMIT,
        )

    def test_rejects_prompt_over_limit_without_truncating(self):
        tokenizer = FakeTokenizer(COGVIDEOX_2B_PROMPT_TOKEN_LIMIT + 1)
        with self.assertRaisesRegex(ValueError, "Refusing inference"):
            validate_cogvideox_prompt("unchanged master prompt", tokenizer)

    def test_rejects_empty_prompt(self):
        with self.assertRaisesRegex(ValueError, "non-empty"):
            count_prompt_tokens("  ", FakeTokenizer(0))

    def test_rejects_invalid_tokenizer_output(self):
        class BrokenTokenizer:
            def __call__(self, prompt, **kwargs):
                return {}
        with self.assertRaisesRegex(ValueError, "input_ids"):
            count_prompt_tokens("prompt", BrokenTokenizer())


if __name__ == "__main__":
    unittest.main()
