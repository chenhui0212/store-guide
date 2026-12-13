import json
from pathlib import Path

from langchain_core.documents import Document


def load_chunks(path: Path) -> list[Document]:
    with path.open(encoding="utf-8") as file:
        return [
            Document(**json.loads(line))
            for line in file
            if line.strip()
        ]
