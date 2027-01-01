import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, call
import subprocess
import pytest

SCRIPTS = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import agensi_runtime_probe as probe  # noqa: E402


class RuntimeProbeTests(unittest.TestCase):
    def test_module_discovery_does_not_import_modules(self):
        with patch.object(probe.importlib.util, "find_spec", return_value=None) as find_spec:
            self.assertFalse(probe.module_available("faster_whisper"))
        find_spec.assert_called_once_with("faster_whisper")

    def test_module_discovery_handles_unavailable_spec(self):
        with patch.object(probe.importlib.util, "find_spec", side_effect=ValueError):
            self.assertFalse(probe.module_available("broken_module"))

    def test_optional_diarization_and_ocr_engines_are_discovered_without_importing(self):
        expected = {"pyannote.audio", "speechbrain", "whisperx", "torchaudio",
                    "transformers", "easyocr", "paddleocr", "df", "demucs",
                    "tensorflow", "tensorflow_hub", "tflite_runtime", "ultralytics", "scenedetect",
                    "bandit_infer", "torch"}
        self.assertTrue(expected.issubset(set(probe.MODULES)))
        with patch.object(probe.importlib.util, "find_spec", return_value=None) as find_spec:
            self.assertFalse(probe.module_available("pyannote.audio"))
        find_spec.assert_called_once_with("pyannote.audio")

    def test_run_command_uses_argument_array_without_shell_and_file_backed_output(self):
        def fake(args, **kwargs):
            kwargs["stdout"].write(b"probe-ok\n")
            return subprocess.CompletedProcess(args=args, returncode=0, stdout=None, stderr=None)
        with patch.object(probe.subprocess, "run", side_effect=fake) as run:
            result = probe.run_command(["python", "-c", "print('probe-ok')"], 5, include_output=True)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["first_line"], "probe-ok")
        self.assertEqual(result["output"], "probe-ok\n")
        self.assertIs(run.call_args.kwargs["shell"], False)
        self.assertNotIn("capture_output", run.call_args.kwargs)
        self.assertTrue(hasattr(run.call_args.kwargs["stdout"], "write"))

    def test_run_command_rejects_output_above_byte_limit(self):
        def fake(args, **kwargs):
            kwargs["stdout"].write(b"0123456789")
            return subprocess.CompletedProcess(args=args, returncode=0, stdout=None, stderr=None)
        with patch.object(probe, "COMMAND_OUTPUT_LIMIT_BYTES", 4):
            with patch.object(probe.subprocess, "run", side_effect=fake):
                result = probe.run_command(["ffprobe"], 5, include_output=True)
        self.assertEqual(result["status"], "output_limit_exceeded")
        self.assertNotIn("output", result)

    def test_run_command_redacts_absolute_paths_from_diagnostics(self):
        with tempfile.TemporaryDirectory() as temp:
            media = Path(temp) / "private-video.mp4"
            def fake(args, **kwargs):
                kwargs["stderr"].write(f"ffprobe failed on {media}".encode())
                return subprocess.CompletedProcess(args=args, returncode=2, stdout=None, stderr=None)
            with patch.object(probe.subprocess, "run", side_effect=fake):
                result = probe.run_command(["ffprobe", str(media)], 5)
        self.assertNotIn(str(media), result["first_line"])
        self.assertIn(media.name, result["first_line"])

    def test_run_command_reports_timeout_without_raising(self):
        with patch.object(probe.subprocess, "run",
                          side_effect=subprocess.TimeoutExpired(["ffprobe"], 20)):
            self.assertEqual(probe.run_command(["ffprobe", "-version"], 2)["status"],
                             "timeout")

    def test_temp_write_check_is_nonfatal_and_reports_permission_errors(self):
        self.assertEqual(probe.check_temp_writing()["status"], "success")
        with patch.object(probe.tempfile, "NamedTemporaryFile",
                          side_effect=PermissionError):
            self.assertEqual(probe.check_temp_writing()["status"], "failed")

    def test_selected_model_directory_checks_only_required_files(self):
        with tempfile.TemporaryDirectory() as temp:
            model = Path(temp) / "chosen-model"
            model.mkdir()
            for name in ("config.json", "model.bin", "tokenizer.json"):
                (model / name).write_bytes(b"test")
            result = probe.inspect_model(str(model))
        self.assertEqual(result["status"], "ready_for_load")
        self.assertEqual(result["name"], "chosen-model")
        self.assertEqual(result["model_bytes"], 4)
        self.assertEqual(result["missing"], [])

    def test_selected_model_directory_reports_missing_assets(self):
        with tempfile.TemporaryDirectory() as temp:
            model = Path(temp) / "partial"
            model.mkdir()
            (model / "config.json").write_text("{}", encoding="utf-8")
            result = probe.inspect_model(str(model))
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(set(result["missing"]), {"model.bin", "tokenizer.json"})

    def test_selected_model_directory_rejects_empty_required_assets(self):
        with tempfile.TemporaryDirectory() as temp:
            model = Path(temp) / "empty"
            model.mkdir()
            for name in ("config.json", "model.bin", "tokenizer.json"):
                (model / name).write_bytes(b"")
            result = probe.inspect_model(str(model))
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(set(result["missing"]), {"config.json", "model.bin", "tokenizer.json"})

    def test_selected_model_directory_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "target"
            target.mkdir()
            link = Path(temp) / "alias"
            link.symlink_to(target, target_is_directory=True)
            result = probe.inspect_model(str(link))
        self.assertEqual(result["status"], "symbolic_link_rejected")

    def test_missing_media_path_is_reported_without_running_ffprobe(self):
        with tempfile.TemporaryDirectory() as temp:
            missing = Path(temp) / "missing.mp4"
            with patch.object(probe, "run_command") as run:
                result = probe.inspect_media(str(missing), "ffprobe", "success")
        self.assertEqual(result["status"], "not_found")
        run.assert_not_called()

    def test_media_metadata_uses_one_ffprobe_call_and_hides_full_path(self):
        metadata = {
            "format": {"format_name": "mov,mp4,m4a", "duration": "3.5"},
            "streams": [
                {"codec_type": "video", "codec_name": "h264", "width": 640, "height": 360},
                {"codec_type": "audio", "codec_name": "aac", "sample_rate": "48000", "channels": 2},
            ],
        }
        with tempfile.TemporaryDirectory() as temp:
            media = Path(temp) / "clip.mp4"
            media.write_bytes(b"sample")
            with patch.object(probe, "run_command", return_value={
                "status": "success", "returncode": 0, "output": json.dumps(metadata)
            }) as run:
                result = probe.inspect_media(str(media), "ffprobe", "success")
        self.assertEqual(result["status"], "file_accessible")
        self.assertEqual(result["name"], "clip.mp4")
        self.assertEqual(result["metadata_probe"]["duration_seconds"], "3.5")
        self.assertEqual([x["type"] for x in result["metadata_probe"]["streams"]],
                         ["video", "audio"])
        run.assert_called_once()
        args = run.call_args.args[0]
        self.assertIn("-protocol_whitelist", args)
        self.assertEqual(args[args.index("-protocol_whitelist") + 1], "file")
        self.assertIn("-format_whitelist", args)
        self.assertEqual(args[args.index("-format_whitelist") + 1], probe.MEDIA_FORMATS)
        self.assertNotIn(temp, json.dumps(result))

    def test_media_probe_rejects_symlink_before_resolving_target(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "clip.mp4"
            target.write_bytes(b"sample")
            link = Path(temp) / "alias.mp4"
            link.symlink_to(target)
            with patch.object(probe, "run_command") as run:
                result = probe.inspect_media(str(link), "ffprobe", "success")
        self.assertEqual(result["status"], "symbolic_link_rejected")
        self.assertEqual(result["name"], "alias.mp4")
        run.assert_not_called()

    def test_media_metadata_is_not_attempted_without_ffprobe_or_subprocess(self):
        with tempfile.TemporaryDirectory() as temp:
            media = Path(temp) / "clip.mp4"
            media.write_bytes(b"sample")
            no_tool = probe.inspect_media(str(media), None, "success")
            no_process = probe.inspect_media(str(media), "ffprobe", "permission_denied")
        self.assertEqual(no_tool["metadata_probe"], "ffprobe_not_found")
        self.assertEqual(no_process["metadata_probe"], "subprocess_unavailable")

    def test_base_report_explicitly_confirms_no_network_or_file_changes(self):
        with patch.object(probe.shutil, "which", return_value=None), \
             patch.object(probe, "module_available", return_value=False), \
             patch.object(probe, "run_command", return_value={
                 "status": "success", "returncode": 0, "first_line": "probe-ok"
             }):
            report = probe.build_report()
        self.assertEqual(report["schema"], probe.SCHEMA)
        self.assertFalse(report["privacy_and_cost"]["network_used"])
        self.assertFalse(report["privacy_and_cost"]["media_uploaded"])
        self.assertFalse(report["privacy_and_cost"]["packages_installed"])
        self.assertFalse(report["privacy_and_cost"]["models_downloaded"])
        self.assertFalse(report["privacy_and_cost"]["user_files_modified"])
        self.assertEqual(report["media_probe"]["status"], "not_requested")

    def test_cli_can_disable_output_cap_and_restores_default(self):
        from io import StringIO
        output = StringIO()
        with patch.object(probe, "build_report", side_effect=lambda media, model_dir: {
            "output_cap": probe.COMMAND_OUTPUT_LIMIT_BYTES
        }), patch("sys.stdout", output):
            code = probe.main(["--no-safety-limits"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.getvalue())["output_cap"], 0)
        self.assertEqual(probe.COMMAND_OUTPUT_LIMIT_BYTES, 1_000_000)

    def test_cli_prints_machine_readable_report(self):
        from io import StringIO
        output = StringIO()
        with patch.object(probe, "build_report", return_value={"schema": probe.SCHEMA}) as build, \
             patch("sys.stdout", output):
            code = probe.main([])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.getvalue())["schema"], probe.SCHEMA)
        build.assert_called_once_with(None, None)


if __name__ == "__main__":
    unittest.main()



def test_compute_backend_probe_is_read_only_and_reports_supported_types(monkeypatch):
    from types import SimpleNamespace
    fake = SimpleNamespace(
        __version__="test-version",
        get_supported_compute_types=lambda device: {"float32", "int8"} if device == "cpu" else {"float16"},
        get_cuda_device_count=lambda: 1,
        get_mps_device_count=lambda: 0,
    )
    monkeypatch.setitem(sys.modules, "ctranslate2", fake)
    monkeypatch.setattr(probe, "module_available", lambda name: True)
    result = probe.inspect_compute_backends()
    assert result["status"] == "queried"
    assert result["model_loaded"] is False
    assert result["model_cache_scanned"] is False
    assert result["backends"]["cpu"]["compute_types"] == ["float32", "int8"]
    assert result["backends"]["cuda"]["device_count"] == 1
    assert result["backends"]["mps"]["status"] == "no_visible_device"


def test_compute_backend_probe_reports_missing_package(monkeypatch):
    monkeypatch.setattr(probe, "module_available", lambda name: False)
    result = probe.inspect_compute_backends()
    assert result == {"status": "package_unavailable", "backends": {}}


def test_probe_cli_can_disable_command_output_caps_and_restores_default():
    original = probe.COMMAND_OUTPUT_LIMIT_BYTES
    captured = []
    def fake_report(media=None, model_dir=None):
        captured.append(probe.COMMAND_OUTPUT_LIMIT_BYTES)
        return {"schema": probe.SCHEMA}
    with patch.object(probe, "build_report", side_effect=fake_report):
        assert probe.main(["--no-safety-limits"]) == 0
        assert probe.main(["--max-output-bytes", "0"]) == 0
    assert captured == [0, 0]
    assert probe.COMMAND_OUTPUT_LIMIT_BYTES == original


def test_probe_cli_rejects_negative_command_output_cap():
    previous = probe.COMMAND_OUTPUT_LIMIT_BYTES
    assert probe.main(["--max-output-bytes", "-1"]) == 2
    assert probe.COMMAND_OUTPUT_LIMIT_BYTES == previous
