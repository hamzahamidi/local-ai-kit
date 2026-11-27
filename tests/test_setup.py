import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_ai_toolbox import cli, setup
from local_ai_toolbox.service import ToolboxError


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.profile = json.loads(setup.PROFILE_FILE.read_text(encoding="utf-8"))
        self.model = cli.model_by_id(self.profile["model"])

    def test_plan_counts_missing_model_and_detects_supported_host(self):
        machine = {"platform": "darwin", "architecture": "arm64", "memory_bytes": 48 * 1024**3}
        with (
            patch.object(setup, "hardware", return_value=machine),
            patch.object(setup, "resolve_model_snapshot", side_effect=ToolboxError("missing")),
        ):
            plan = setup.installation_plan(self.model, self.profile)
        self.assertTrue(plan["supported"])
        self.assertEqual(plan["model_bytes_reserved"], self.model["size_bytes"])

    def test_plan_rejects_profile_catalog_revision_drift(self):
        profile = {**self.profile, "revision": "0" * 40}
        with self.assertRaisesRegex(ToolboxError, "disagree"):
            setup.installation_plan(self.model, profile)

    def test_checksum_detects_same_size_content_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            snapshot = Path(directory)
            file = snapshot / "weights.safetensors"
            file.write_bytes(b"original")
            profile = {"sha256": {file.name: hashlib.sha256(b"original").hexdigest()}}
            with patch.object(setup, "resolve_model_snapshot", return_value=snapshot):
                self.assertEqual(setup.verify_model(self.model, profile), snapshot)
                file.write_bytes(b"modified")
                with self.assertRaisesRegex(ToolboxError, "SHA-256 mismatch"):
                    setup.verify_model(self.model, profile)
