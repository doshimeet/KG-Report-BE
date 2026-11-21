"""The deploy script, run against a stand-in for az that only writes down what it is called with."""
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "deploy" / "azure.sh"
pytestmark = pytest.mark.skipif(not SCRIPT.exists(), reason="the script is not in this copy of the code")
STAND_IN = """#!/bin/sh
printf '%s\\n' "$@" >> "$AZ_LOG"
case " $* " in *" --query "*) exit 0 ;; *" show "*) exit "${SHOW:-1}" ;; esac
"""


def deploy(folder, **changed):
    """Runs the script with the settings of the example file. Returns how it ended and every word az was given."""
    (folder / "az").write_text(STAND_IN)
    (folder / "az").chmod(0o755)
    (folder / "settings").write_text((ROOT / ".env.azure.example").read_text())
    env = {"PATH": f"{folder}:{os.environ['PATH']}", "AZ_LOG": str(folder / "log"), "RESOURCE_GROUP": "rg",
           "REGISTRY": "reg", "TAG": "abc1234", "SETTINGS": str(folder / "settings")} | changed
    ended = subprocess.run(["bash", str(SCRIPT)], cwd=ROOT, env=env, capture_output=True, text=True)
    return ended, (folder / "log").read_text().split("\n") if (folder / "log").exists() else []


def test_a_first_run_makes_both_apps_and_keeps_passwords_as_secrets(tmp_path):
    ended, words = deploy(tmp_path)
    assert ended.returncode == 0, ended.stderr
    assert words.count("create") == 3 and "update" not in words
    assert "reg.azurecr.io/atlas-backend:abc1234" in words and "ROLE=api" in words and "ROLE=worker" in words
    assert "DATABASE_URL=secretref:database-url" in words and any(word.startswith("database-url=mssql") for word in words)
    assert not any(word.startswith(("DATABASE_URL=mssql", "QUEUE_CONNECTION=Endpoint", "MODEL_KEY=<")) for word in words)
    # A value with quotes, brackets or semicolons reaches az as one word.
    assert 'CORS_ORIGINS=["https://<web-app-address>"]' in words
    assert words[words.index("--ingress") + 1] == "internal"


def test_a_later_run_changes_the_image_and_the_settings(tmp_path):
    ended, words = deploy(tmp_path, SHOW="0")
    assert ended.returncode == 0, ended.stderr
    assert words.count("update") == 2 and "create" not in words and words.count("--set-env-vars") == 2


def test_an_open_api_is_not_put_on_a_public_address(tmp_path):
    ended, words = deploy(tmp_path, INGRESS="external")
    assert ended.returncode == 1 and "Keep INGRESS=internal" in ended.stderr and words == []
