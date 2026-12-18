"""Build a blind inference bundle without raw CSV or evaluation labels."""
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from src.guide_eval import load
from src.llm.prompts import build_messages


def requests_for_eval():
    pool = load("fewshot")
    by_label = [pool[pool.label_tp == label].sample(2, random_state=42)
                for label in (True, False)]
    examples = []
    for i in range(2):
        for group in by_label:
            ex = group.iloc[i]
            examples.append(dict(text=ex.text, label_tp=bool(ex.label_tp),
                                 triage_priority="medium" if ex.label_tp else "low"))
    return [dict(alert_id=row.alert_id,
                 messages=build_messages({"text": row.text}, examples, show_level=False,
                                         text_fn=lambda item: item["text"]))
            for row in load("eval").itertuples()]


if __name__ == "__main__":
    with ZipFile("guide_machine2.zip", "w", compression=ZIP_DEFLATED) as z:
        for name in ("src/__init__.py", "src/llm/__init__.py", "src/llm/cache.py",
                     "src/llm/runner.py", "src/llm/client.py", "src/llm/parse.py", "src/llm/guide.py"):
            z.write(name)
        z.writestr("requests.json", json.dumps(requests_for_eval(), ensure_ascii=False))
        z.writestr("requirements.txt", "\n".join(
            s for s in Path("requirements.txt").read_text().splitlines()
            if s.startswith(("jsonschema==", "requests=="))) + "\n")
        z.writestr("README.txt", """GUIDE | Windows PowerShell | Python 3.12 + Ollama
Extract into a fresh folder. Open PowerShell there. Start Ollama and run:
py -3.12 -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
ollama pull qwen3:8b
ollama list > models.txt
ollama --version > ollama_version.txt
.\\.venv\\Scripts\\python.exe -m src.llm.guide

Resume by repeating the last line in the same directory. Keep the JSONL files.
Return guide_predictions.jsonl (1200 lines), models.txt and ollama_version.txt.
Keep guide_cache.jsonl for reproducibility. Use local Ollama only.
""")
