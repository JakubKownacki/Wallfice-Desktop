"""Jawna próba z prawdziwymi wagami. Nie jest częścią automatycznych testów jednostkowych."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic

from wallfice.ai.analysis import analyze
from wallfice.ai.engine import Server
from wallfice.readers.files import read_file
from wallfice.storage.workspace import Workspace

if __name__ == "__main__":
    cli = argparse.ArgumentParser(
        description="Uruchom rzeczywistą próbę odczytu źródeł."
    )
    cli.add_argument("--gguf", type=Path, required=True)
    cli.add_argument("--silnik", type=Path, help="Domyślnie dołączony silnik Windows.")
    cli.add_argument("--raport", type=Path, required=True)
    cli.add_argument("pliki", type=Path, nargs="+")
    cli.add_argument(
        "--polecenie",
        default="Porównaj wszystkie oferty na rok. Pokaż też koszt na stanowisko, podstawę VAT i warunki rezygnacji.",
    )
    args = cli.parse_args()
    clock = monotonic()
    with TemporaryDirectory() as h:
        ws = Workspace(h)
        try:
            project = ws.new_project("Próba")
            ws.review_import(project, True)
            for path in args.pliki:
                ws.ingest(project, read_file(path))
            docs = [ws.source(s["id"]) for s in ws.sources(project)]
            stop = Event()

            def progress(msg):
                if "%" not in msg:
                    print(msg, flush=True)

            with Server(
                args.gguf.resolve(),
                stop,
                progress,
                args.silnik.resolve() if args.silnik else None,
            ) as model:
                result = analyze(model, args.polecenie, docs, stop, progress)
            result["seconds"] = round(monotonic() - clock, 1)
            args.raport.write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        finally:
            ws.db.close()
