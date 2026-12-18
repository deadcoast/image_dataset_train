"""Run with the local trainer interpreter to use its two actual SDXL tokenizers."""

import json
import sys
from pathlib import Path


def fit(text, encoders):
    text = " ".join(text.split())
    while text:
        sizes = [
            len(tokenizer(text, truncation=False, verbose=False).input_ids)
            for tokenizer in encoders
        ]
        if max(sizes) <= 77:
            return text, sizes
        # Trim complete tags first, then words in a long prose caption.
        text = text.rpartition("," if "," in text else " ")[0].strip()
    raise ValueError("The activation word or first caption item is too long.")


def main(folder):
    from huggingface_hub.constants import HF_HUB_CACHE
    from transformers import CLIPTokenizer

    cache = Path(HF_HUB_CACHE) / "models--stabilityai--stable-diffusion-xl-base-1.0"
    if not (cache / "refs/main").is_file():
        raise FileNotFoundError("Install the local SDXL base tokenizers before training.")
    config = cache / "snapshots" / (cache / "refs/main").read_text().strip()
    encoders = [
        CLIPTokenizer.from_pretrained(str(config / name), local_files_only=True)
        for name in ("tokenizer", "tokenizer_2")
    ]
    path = folder / "pairs.jsonl"
    entries = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    for item in entries:
        filename = folder / "images" / Path(item["file_name"]).with_suffix(".txt").name
        caption = filename.read_text(encoding="utf-8-sig").strip()
        text, sizes = fit(caption, encoders)
        if text != caption:
            filename.write_text(text, encoding="utf-8")
            item["flags"].append("Trimmed to fit SDXL")
        item.update(tokens=sizes, text=text)
    path.write_text("".join(json.dumps(row) + "\n" for row in entries), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
