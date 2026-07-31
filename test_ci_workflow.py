"""Regression tests for embedded shell behavior in the CI workflow."""

import json
import os
import subprocess
import tempfile
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

WORKFLOW = Path(".github/workflows/ci.yaml")


def _extract_step_script(step_name: str) -> str:
    data = yaml.safe_load(WORKFLOW.read_text())
    for job in data["jobs"].values():
        for step in job.get("steps", []):
            if step.get("name") == step_name:
                return step["run"]
    raise ValueError(f"Step {step_name!r} not found")


def test_wait_for_services_ready_fails_on_timeout():
    """The service-readiness step must exit non-zero when services never respond."""
    script = _extract_step_script("Wait for Services Ready")
    script = script.replace("MAX_ATTEMPTS=120", "MAX_ATTEMPTS=3").replace("sleep 2", "sleep 0")
    script = "curl() { return 1; }\ndocker() { echo none; }\n" + script
    with tempfile.NamedTemporaryFile(mode="w", suffix=".sh", delete=False) as f:
        f.write(script)
        f.flush()
        result = subprocess.run(["bash", f.name], capture_output=True, text=True)
    os.unlink(f.name)
    assert result.returncode != 0, (
        f"Expected step to fail when services never become ready, but it exited 0.\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )


def test_prepare_html_fails_when_no_notebook_output_exists():
    """The HTML preparation step must fail fast when no notebook HTML was produced."""
    script = _extract_step_script("Prepare HTML for pytest")
    with tempfile.TemporaryDirectory() as tmpdir:
        adapted = script.replace("notebook_output", tmpdir)
        with tempfile.NamedTemporaryFile(mode="w", suffix=".sh", delete=False) as f:
            f.write(adapted)
            f.flush()
            result = subprocess.run(["bash", f.name], capture_output=True, text=True)
        os.unlink(f.name)
    assert result.returncode != 0, (
        f"Expected step to fail when no HTML output exists, but it exited 0.\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )


def test_notebook_api_key_replacement_handles_special_characters():
    """The notebook API key placeholder replacement must tolerate sed metacharacters."""
    notebook = {
        "cells": [{"cell_type": "code", "source": ["api_key = \"nvapi-your-api-key\""]}]
    }
    special_key = "nvapi|special&key$val"
    with tempfile.TemporaryDirectory() as tmpdir:
        nb_path = Path(tmpdir) / "notebook.ipynb"
        nb_path.write_text(json.dumps(notebook))
        script = _extract_step_script("Preprocess Notebook - Replace API Key Placeholders")
        adapted = script.replace("notebooks/get_started_nvidia_api.ipynb", str(nb_path))
        env = os.environ.copy()
        env["NVIDIA_API_KEY"] = special_key
        with tempfile.NamedTemporaryFile(mode="w", suffix=".sh", delete=False) as f:
            f.write(adapted)
            f.flush()
            result = subprocess.run(["bash", f.name], env=env, capture_output=True, text=True)
        os.unlink(f.name)
        assert result.returncode == 0, (
            f"API key replacement failed for key containing sed metacharacters: {special_key!r}\n"
