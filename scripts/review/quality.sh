#!/usr/bin/env bash
# Disposable Ubuntu runner only. Never pass secrets into this process.
set -euo pipefail
: "${RUNNER_TEMP:?Use a disposable build worker}"
python3 -m venv "$RUNNER_TEMP/wallfice-checks"
source "$RUNNER_TEMP/wallfice-checks/bin/activate"
export PYTHONDONTWRITEBYTECODE=1 QT_QPA_PLATFORM=offscreen
export PYTHONPATH="$PWD/src:$PWD" WALLFICE_HOME="$RUNNER_TEMP/local-profile"
# The production hashes are specific to Windows. Linux tests use the same versions.
cut -d' ' -f1 tools/wheels.txt > "$RUNNER_TEMP/qa-requirements.txt"
python -m pip install --only-binary=:all: -r "$RUNNER_TEMP/qa-requirements.txt" pytest
python -m pip check
python -m compileall -q src tests scripts tools
python -I scripts/review/check.py
python scripts/review/history_check.py
python -I scripts/review/beta_inventory.py
python tools/prepare.py --models-only
python scripts/windows/demo_data.py
python scripts/review/fixtures.py
python scripts/review/legacy_fixture.py
python scripts/review/resources.py
python scripts/review/site_catalog.py --check
npm install --prefix "$RUNNER_TEMP/dom" --ignore-scripts --no-fund --no-audit jsdom@26.1.0
NODE_PATH="$RUNNER_TEMP/dom/node_modules" python scripts/review/mail_check.py
python scripts/windows/test_components.py -v
python scripts/review/test_installation.py -v
python scripts/windows/test_release.py
python tests/scenariusz_desktop.py "$RUNNER_TEMP/desktop.png"
python tests/scenariusz_dostawy12.py "$RUNNER_TEMP/delivery"
python scripts/qa11/roundtrip.py
for scale in 1 1.25 1.5 1.75 2; do
    QT_SCALE_FACTOR=$scale python scripts/review/layout.py "$RUNNER_TEMP/display"
done
python scripts/review/suite.py "$RUNNER_TEMP/results"
