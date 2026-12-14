"""Portable Windows GUI launcher. All application data stays in the user profile."""

if __name__ == "__main__":
    import sys
    if sys.argv[1:]==["--rescue"]:
        from wallfice.ui.rescue import main
        raise SystemExit(main())
    try:
        from wallfice.__main__ import main

        exit_code = main()
    except Exception:
        import ctypes
        import os
        import traceback
        from pathlib import Path

        home = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Wallfice"
        home.mkdir(parents=True, exist_ok=True)
        log = home / "start-error.txt"
        log.write_text(traceback.format_exc(), encoding="utf-8")
        ctypes.windll.user32.MessageBoxW(
            None,
            "Nie udało się otworzyć programu. Szczegóły:\n" + str(log),
            "Wallfice",
            16,
        )
        exit_code = 1
    raise SystemExit(exit_code)
