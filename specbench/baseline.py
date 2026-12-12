"""Run the small Qwen baseline locally on CPU, without an API key."""

import argparse
import json
from pathlib import Path

from .__main__ import HERE, read_rows
from .prompts import messages_for
from .scoring import evaluate


def main():
    import torch
    import transformers
    from huggingface_hub import model_info
    from transformers import AutoModelForCausalLM, AutoTokenizer

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Новый каталог результатов")
    parser.add_argument("--revision", default="7ae557604adf67be50417f59c2c2f167def9a775")
    parser.add_argument("--prompt", choices=("zero-shot", "few-shot"), default="zero-shot")
    args = parser.parse_args()
    model_id = "Qwen/Qwen2.5-0.5B-Instruct"
    revision = model_info(model_id, revision=args.revision).sha
    tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision)
    model = AutoModelForCausalLM.from_pretrained(model_id, revision=revision, use_safetensors=True,
                                                torch_dtype=torch.float32).eval()
    cases = read_rows(HERE / "cases.jsonl")
    args.output.mkdir(parents=True, exist_ok=False)
    metadata = {"model": model_id, "revision": revision, "torch": str(torch.__version__),
                "transformers": transformers.__version__, "max_new_tokens": 192, "do_sample": False, "prompt": args.prompt}
    (args.output / "model.json").write_text(json.dumps(metadata, indent=2) + "\n")
    predictions = {}
    with (args.output / "predictions.jsonl").open("w", encoding="utf-8") as stream, torch.inference_mode():
        for case in cases.values():
            messages = messages_for(case["text"], args.prompt)
            tokens = tokenizer.apply_chat_template(messages, add_generation_prompt=True,
                                                   tokenize=True, return_tensors="pt")
            output = model.generate(tokens, attention_mask=torch.ones_like(tokens),
                                    max_new_tokens=192, do_sample=False, pad_token_id=tokenizer.eos_token_id)
            raw = tokenizer.decode(output[0, tokens.shape[1]:], skip_special_tokens=True).strip()
            entry = {"id": case["id"], "raw": raw}
            try:
                entry["prediction"] = json.loads(raw)
            except ValueError:
                entry["error"] = "invalid_json"
            predictions[case["id"]] = entry
            print(json.dumps(entry, ensure_ascii=False), file=stream, flush=True)
    report = evaluate(list(cases.values()), predictions)
    (args.output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(f"{model_id}: valid={report['valid']}/{len(cases)}, exact={report['exact']}/{len(cases)}")


if __name__ == "__main__":
    main()
