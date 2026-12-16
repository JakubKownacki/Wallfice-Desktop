"""Run only with the interpreter from an isolated Windows test installation."""

from pathlib import Path
import tempfile
import sys
from threading import Event

root = Path(sys.executable).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
from wallfice.ai.engine import MODEL, Server
from wallfice.ui.comparison import model_path
from wallfice.office import guard, project_pack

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
        plan = project_pack.propose(server, "Warsztaty malowania krajobrazu nad jeziorem")
        if len(plan.splitlines()) != 4:
            raise ValueError("Incomplete project plan")
    from PySide6.QtWidgets import QApplication
    app = QApplication([])
    files = project_pack.render("Warsztaty malowania", plan,
        [("Papier", "12", "ark.", "4,90", "Materiały")], "netto", project_pack.FORMATS)
    if set(files) != set(project_pack.FORMATS) or b"58,80" in files["html"]:
        raise ValueError("Project outputs or web privacy setting incorrect")
    print("OK local project plan and five outputs, web prices excluded")
    print("OK Qwen GGUF verified, loaded and tested on CPU")
