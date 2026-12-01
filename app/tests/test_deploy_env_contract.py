"""Deployment contract for the sign-in account (docker-compose.openship.yml + deploy/start.sh).

The OpenShip deployment supplies the one demo account through the shared POC convention DEMO_USERNAME / DEMO_PASSWORD.
deploy/start.sh turns them into a PBKDF2 hash with the existing ``smartparser.webapp.auth set-password`` command, so the
password itself never reaches the application server. Only the variable names are checked here: authentication itself is
covered by test_webapp_auth.py and is unchanged.

Not the application variables, so deliberately left alone: audit event types (ANALYST_INVESTIGATION_ACCEPTED, ...) and
the developer/test tooling variables RF_DEMO_EMAIL, RF_DEMO_PASSWORD, RF_USER, RF_PW, RF_TEST_PW, FIX8_PW."""
import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
COMPOSE = REPO / "docker-compose.openship.yml"
START = REPO / "deploy" / "start.sh"
OLD_NAMES = ("ANALYST_USERNAME", "ANALYST_PASSWORD")


def _app_environment() -> dict:
    return yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))["services"]["app"]["environment"]


def test_compose_forwards_the_demo_credentials_from_the_deployment_environment():
    env = _app_environment()
    # Passed through unchanged and without a default: the values exist only in the deployment secrets.
    assert env["DEMO_USERNAME"] == "${DEMO_USERNAME}"
    assert env["DEMO_PASSWORD"] == "${DEMO_PASSWORD}"
    assert not [k for k in env if k in OLD_NAMES]


def test_start_script_creates_the_account_from_the_demo_variables():
    sh = START.read_text(encoding="utf-8")
    assert 'if [ -n "${DEMO_USERNAME:-}" ] && [ -n "${DEMO_PASSWORD:-}" ]; then' in sh
    # The existing set-password command: username as an argument, the password only by variable name.
    create = sh.index('--username "$DEMO_USERNAME" --password-env DEMO_PASSWORD')
    assert "smartparser.webapp.auth set-password" in sh[:create]
    # The password leaves the environment before the server starts, and a missing account fails closed.
    assert create < sh.index("unset DEMO_PASSWORD") < sh.index("exec python")
    assert 'echo "No sign-in account: set DEMO_USERNAME and DEMO_PASSWORD."; exit 1' in sh
    assert '--reviewer-id "${DEMO_USERNAME:-' in sh
    assert "--auth-file \"$AUTH\"" in sh


def test_old_variable_names_are_gone_from_the_deployment():
    for path in (COMPOSE, START):
        text = path.read_text(encoding="utf-8")
        assert not [n for n in OLD_NAMES if n in text], path.name


def test_no_credential_values_in_the_deployment_files():
    # Only the variable names are committed; the values come from the deployment secrets (the repository is public).
    for path in (COMPOSE, START, REPO / "deploy" / "README.md"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"DEMO_PASSWORD(=|:[ \t]+)[^$\s]", text), path.name    # NAME=value or YAML NAME: value
        assert "money2020" not in text.lower(), path.name
