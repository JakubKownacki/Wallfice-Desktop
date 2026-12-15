"""Run only with the interpreter from an isolated Windows test installation."""

from pathlib import Path
import tempfile
import sys
from threading import Event

root = Path(sys.executable).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
from wallfice.ai.engine import MODEL, Server
from wallfice.ui.comparison import model_path
from wallfice.office import guard

with tempfile.TemporaryDirectory() as folder:
    home = Path(folder)
    guard.network(home, True)
    path = model_path(home)
    if path != root / "models" / MODEL or not path.is_file():
        raise ValueError("Missing installation model")
    schema = {
        "type": "object",
        "properties": {"result": {"type": "integer"}},
        "additionalProperties": False,
        "required": ["result"],
    }
    with Server(path, Event(), lambda _: None) as server:
        answer = server.ask(
            "Policz sumę dwóch podanych liczb. Zwróć liczbę całkowitą w polu result.",
            [12, 25],
            schema,
            64,
        )
        if answer != {"result": 37}:
            raise ValueError("Unexpected local inference result")
    print("OK Qwen GGUF verified, loaded and tested on CPU")
