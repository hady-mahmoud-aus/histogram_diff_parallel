"""Real Tk controls and independent byte-level backend checks."""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch
import sync_gui
from sync_gui import SyncApp, available_threads, command, decode_plan, execute

OUT = Path(sys.argv.pop(1)).resolve() if len(sys.argv) > 1 else Path("evidence").resolve()
OUT.mkdir(parents=True, exist_ok=True)


def tree(root):
    result = {}
    for base, dirs, files in os.walk(os.fsencode(root)):
        for name in dirs + files:
            p = os.path.join(base, name)
            rel = os.path.relpath(p, os.fsencode(root))
            result[rel] = None if name in dirs else Path(os.fsdecode(p)).read_bytes()
    return result


def manifest(source, dest, entries):
    body = b"PARSYNC\t1\nS\t" + os.fsencode(source.resolve()).hex().encode() + b"\nD\t" + os.fsencode(dest.resolve()).hex().encode() + b"\n"
    for p, value in sorted(entries.items()):
        if value is not None:
            body += b"F\t%d\t%s\t%s\n" % (len(value), hashlib.sha256(value).hexdigest().encode(), p.hex().encode())
    return body + b"END\t" + hashlib.sha256(body).hexdigest().encode() + b"\n"


def plan(rows):
    return b"".join(op.encode() + b"\t" + p.hex().encode() + b"\n" for op, p in rows)


class GUI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.src, self.dst, self.state = (self.base / n for n in ("src", "dst", "state"))
        self.src.mkdir()
        self.dst.mkdir()
        self.root = tk.Tk()
        self.addCleanup(self.destroy)
        self.calls = []
        self.app = SyncApp(self.root, self.run_backend)
        self.assertFalse(self.app.custom_state.get())
        self.app.custom_state.set(True)
        for entry, path in zip(self.app.entries, (self.src, self.dst, self.state)):
            entry.insert(0, str(path))
        self.root.update()

    def destroy(self):
        if self.root.winfo_exists():
            self.root.destroy()

    def run_backend(self, config, apply):
        argv, env = command(config, apply)
        result = execute(config, apply)
        record = dict(argv=argv, env={k: env.get(k) for k in ("OMP_NUM_THREADS", "OMP_SCHEDULE", "OMP_DYNAMIC", "OMP_MAX_ACTIVE_LEVELS")}, code=result[0], stdout=result[1].hex(), stderr=result[2].hex(), wall=result[3])
        self.calls.append(record)
        with (OUT / "cli.jsonl").open("a") as f:
            f.write(json.dumps(record) + "\n")
        return result

    def wait(self):
        deadline = time.monotonic() + 15
        while self.app.busy and not self.app.pending:
            self.root.update()
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.005)
        self.root.update()

    def click(self, button):
        button.invoke()
        self.wait()

    def choose(self, mode, threads="4", schedule="dynamic,1"):
        for cb, value in zip(self.app.selectors, (mode, threads, schedule)):
            if str(cb.cget("state")) != "disabled":
                cb.set(value)
                cb.event_generate("<<ComboboxSelected>>")
        self.root.update()

    def screenshot(self, name):
        self.root.update()
        subprocess.run(["import", "-window", str(self.root.winfo_id()), str(OUT / (name + ".png"))], check=True)

    def test_automatic_state(self):
        state_home = self.base / "app-state"
        with patch.dict(os.environ, {"XDG_STATE_HOME": str(state_home)}):
            self.app.custom_state.set(False)
            self.root.update()
            self.assertFalse(self.app.entries[2].winfo_ismapped())
            self.assertFalse(self.app.browse_buttons[2].winfo_ismapped())
            (self.src / "a").write_bytes(b"one")
            self.click(self.app.preview_button)
            self.assertEqual(self.calls[-1]["code"], 0)
            state = Path(self.calls[-1]["argv"][4])
            self.assertEqual(state.parent, state_home / "parsync" / "manifests")
            self.assertFalse(state.exists())
            self.assertEqual(bytes.fromhex(self.calls[-1]["stdout"]),
                             plan([("copy", b"a"), ("version-new", b"a")]))
            self.click(self.app.apply_button)
            self.click(self.app.confirm_button)
            self.assertEqual(tree(self.dst), tree(self.src))
            self.assertEqual(state.read_bytes(), manifest(self.src, self.dst, tree(self.src)))
            self.choose("serial")
            self.click(self.app.preview_button)
            self.assertEqual(Path(self.calls[-1]["argv"][4]), state)
            self.assertEqual(bytes.fromhex(self.calls[-1]["stdout"]), plan([("skip", b"a")]))
            (self.src / "a").write_bytes(b"two")
            self.click(self.app.preview_button)
            self.assertEqual(bytes.fromhex(self.calls[-1]["stdout"]),
                             plan([("update", b"a"), ("version-changed", b"a")]))
            other = self.base / "other"
            other.mkdir()
            self.app.vars[1].set(str(other))
            self.assertIsNone(self.app.preview)
            self.click(self.app.preview_button)
            self.assertNotEqual(Path(self.calls[-1]["argv"][4]), state)
            self.assertEqual(bytes.fromhex(self.calls[-1]["stdout"]),
                             plan([("copy", b"a"), ("version-new", b"a")]))
            self.assertNotEqual(sync_gui.automatic_manifest(str(self.dst), str(self.src)), str(state))
            self.assertEqual(sync_gui.automatic_manifest(str(self.src) + "/.", str(self.dst)), str(state))
            self.app.vars[1].set(str(self.dst))
            self.click(self.app.preview_button)
            self.app.custom_state.set(True)
            self.root.update()
            self.assertTrue(self.app.entries[2].winfo_ismapped())
            self.assertIsNone(self.app.preview)
            self.click(self.app.preview_button)
            self.assertEqual(Path(self.calls[-1]["argv"][4]), self.state)
            self.assertFalse(self.state.exists())

    def test_automatic_state_overlap(self):
        self.app.custom_state.set(False)
        state_home = self.src / "state"
        with patch.dict(os.environ, {"XDG_STATE_HOME": str(state_home)}):
            self.click(self.app.preview_button)
            self.assertIn("overlaps", self.app.status.get())
            self.assertFalse(state_home.exists())
            self.assertFalse(self.calls)
            self.app.custom_state.set(True)
            self.click(self.app.preview_button)
            self.assertEqual(self.calls[-1]["code"], 0)

    def test_end_to_end(self):
        self.assertEqual(tuple(v.get() for v in self.app.vars[3:]), ("parallel", "4", "dynamic,1"))
        self.assertNotIn("1", self.app.selectors[1].cget("values"))
        for mode, threads, schedule in (("serial", "4", "dynamic,1"), ("parallel", "2", "static"), ("parallel", "4", "static"), ("parallel", "2", "dynamic,1"), ("parallel", "4", "dynamic,1")):
            for root in (self.src, self.dst):
                for p in root.iterdir():
                    if p.is_dir():
                        p.rmdir()
                    else:
                        p.unlink()
            self.state.unlink(missing_ok=True)
            for root in (self.src, self.dst):
                (root / "same").write_bytes(b"same")
                (root / "update").write_bytes(b"old")
                (root / "remove").write_bytes(b"gone")
            old = tree(self.src)
            self.state.write_bytes(manifest(self.src, self.dst, old))
            (self.src / "remove").unlink()
            (self.src / "update").write_bytes(b"\x00new")
            (self.src / "empty").mkdir()
            (self.dst / "obsolete").mkdir()
            unusual = b"weird\t\n\\\xff"
            with open(os.path.join(os.fsencode(self.src), unusual), "wb") as f:
                f.write(b"\xff\x00")
            expected_tree = tree(self.src)
            expected_plan = plan([("mkdir", b"empty"), ("skip", b"same"), ("update", b"update"), ("copy", unusual), ("delete", b"remove"), ("rmdir", b"obsolete"), ("version-removed", b"remove"), ("version-changed", b"update"), ("version-new", unusual)])
            before = tree(self.dst), self.state.read_bytes()
            if mode == "parallel" and threads == "2":
                config = tuple(str(p) for p in (self.src, self.dst, self.state)) + ("parallel", "1", schedule)
                code, raw, _, _ = self.run_backend(config, False)
                self.assertEqual((code, raw), (0, expected_plan))
                self.assertEqual((tree(self.dst), self.state.read_bytes()), before)
            self.choose(mode, threads, schedule)
            self.assertEqual(str(self.app.selectors[1].cget("state")), "disabled" if mode == "serial" else "readonly")
            self.click(self.app.preview_button)
            self.assertEqual(bytes.fromhex(self.calls[-1]["stdout"]), expected_plan)
            self.assertEqual((tree(self.dst), self.state.read_bytes()), before)
            self.assertIn(repr(unusual), self.app.plan.get("1.0", "end"))
            self.assertNotIn("--apply", self.calls[-1]["argv"])
            if mode == "parallel":
                self.assertEqual(self.calls[-1]["env"]["OMP_NUM_THREADS"], threads)
                self.assertEqual(self.calls[-1]["env"]["OMP_SCHEDULE"], schedule)
            else:
                self.assertTrue(self.calls[-1]["argv"][0].endswith("/parsync"))
            self.click(self.app.apply_button)
            self.assertEqual((tree(self.dst), self.state.read_bytes()), before)
            self.assertIn("2 delete/rmdir", self.app.status.get())
            self.assertIn(str(self.dst), self.app.status.get())
            confirmation = self.app.status.get()
            self.root.tk.call(self.root.protocol("WM_DELETE_WINDOW"))
            self.assertEqual(self.app.status.get(), confirmation)
            self.assertTrue(self.root.winfo_exists())
            if mode == "parallel" and threads == "4" and schedule == "dynamic,1":
                self.screenshot("confirmation")
            self.click(self.app.cancel_button)
            self.assertEqual((tree(self.dst), self.state.read_bytes()), before)
            self.assertEqual(str(self.app.apply_button.cget("state")), "disabled")
            self.click(self.app.preview_button)
            self.click(self.app.apply_button)
            self.click(self.app.confirm_button)
            self.assertEqual(self.calls[-1]["code"], 0)
            self.assertEqual(bytes.fromhex(self.calls[-1]["stdout"]), expected_plan)
            self.assertEqual(tree(self.dst), expected_tree)
            self.assertEqual(self.state.read_bytes(), manifest(self.src, self.dst, expected_tree))
            self.assertEqual(str(self.app.apply_button.cget("state")), "disabled")
            if mode == "parallel" and threads == "4":
                self.screenshot("applied")
            self.click(self.app.preview_button)
            expected_idle = plan([("skip", p) for p in sorted(expected_tree)])
            self.assertEqual(bytes.fromhex(self.calls[-1]["stdout"]), expected_idle)
            self.click(self.app.apply_button)
            self.click(self.app.confirm_button)
            self.assertEqual(self.calls[-1]["code"], 0)
            self.assertEqual(bytes.fromhex(self.calls[-1]["stdout"]), expected_idle)
            self.assertEqual(tree(self.dst), expected_tree)
            self.assertEqual(self.state.read_bytes(), manifest(self.src, self.dst, expected_tree))

    def test_invalidation_errors(self):
        (self.src / "a").write_bytes(b"a")
        self.click(self.app.preview_button)
        self.app.entries[2].insert("end", "2")
        self.assertEqual(str(self.app.apply_button.cget("state")), "disabled")
        self.click(self.app.preview_button)
        (self.src / "b").write_bytes(b"b")
        self.click(self.app.apply_button)
        self.assertIn("Plan changed", self.app.status.get())
        self.assertEqual(tree(self.dst), {})
        self.assertFalse(Path(str(self.state) + "2").exists())
        self.assertEqual(str(self.app.apply_button.cget("state")), "disabled")
        self.app.entries[1].delete(0, "end")
        self.app.entries[1].insert(0, str(self.src))
        self.click(self.app.preview_button)
        self.assertIn("Preview failed", self.app.status.get())
        self.assertNotEqual(self.calls[-1]["code"], 0)
        self.app.entries[1].delete(0, "end")
        self.app.entries[1].insert(0, str(self.dst))
        Path(str(self.state) + "2").write_bytes(b"broken")
        self.click(self.app.preview_button)
        self.assertIn("Preview failed", self.app.status.get())
        self.assertEqual(tree(self.dst), {})
        self.assertEqual(Path(str(self.state) + "2").read_bytes(), b"broken")

    def test_max_threads(self):
        count = len(os.sched_getaffinity(0))
        self.assertEqual(available_threads(), count)
        option = f"Max ({count})"
        if count == 1:
            self.assertNotIn(option, self.app.selectors[1].cget("values"))
            return
        self.assertIn(option, self.app.selectors[1].cget("values"))
        (self.src / "new").write_bytes(b"max")
        self.choose("parallel", option, "dynamic,1")
        self.click(self.app.preview_button)
        self.assertEqual(self.calls[-1]["env"]["OMP_NUM_THREADS"], str(count))
        self.assertEqual(self.calls[-1]["code"], 0)
        self.click(self.app.apply_button)
        self.click(self.app.confirm_button)
        self.assertEqual(self.calls[-1]["env"]["OMP_NUM_THREADS"], str(count))
        self.assertEqual(self.calls[-1]["code"], 0)
        self.assertEqual(tree(self.dst), tree(self.src))
        self.assertEqual(self.state.read_bytes(), manifest(self.src, self.dst, tree(self.src)))
        self.choose("serial")
        self.assertEqual(str(self.app.selectors[1].cget("state")), "disabled")
        self.click(self.app.preview_button)
        self.assertTrue(self.calls[-1]["argv"][0].endswith("/parsync"))

    def test_linux_browse(self):
        self.click(self.app.preview_button)
        old = self.app.preview
        with patch("sync_gui.windows_picker_available", return_value=False):
            with patch("sync_gui.filedialog.askdirectory", return_value="") as dialog:
                self.click(self.app.browse_buttons[0])
                dialog.assert_called_once_with(parent=self.root, mustexist=True)
                self.assertEqual(self.app.preview, old)
            replacement = self.base / "other source"
            replacement.mkdir()
            with patch("sync_gui.filedialog.askdirectory", return_value=str(replacement)):
                self.click(self.app.browse_buttons[0])
            self.assertEqual(self.app.vars[0].get(), str(replacement))
            self.assertIsNone(self.app.preview)
            with patch("sync_gui.filedialog.asksaveasfilename", return_value=str(self.state)) as dialog:
                self.click(self.app.browse_buttons[2])
                dialog.assert_called_once_with(parent=self.root, confirmoverwrite=False)
            self.assertFalse(self.state.exists())

    def test_windows_browse_bridge(self):
        # Mock only the Windows process boundary; exercise actual Tk Browse controls.
        win_path = "C:\\Users\\Test\\a $' café"
        selected = self.base / "a $' café"
        selected.mkdir()
        manifest_path = selected / "state"
        observed = []

        def process(argv, **kwargs):
            observed.append(argv)
            self.assertEqual(kwargs, dict(capture_output=True, check=True,
                                          timeout=sync_gui.PICKER_TIMEOUT if argv[0] == "powershell.exe" else 5))
            if argv[0] == "powershell.exe":
                script = base64.b64decode(argv[-1]).decode("utf-16-le")
                self.assertEqual(argv[1:-1], ["-NoProfile", "-STA", "-EncodedCommand"])
                self.assertIn("$owner.TopMost = $true", script)
                self.assertIn("$owner.ShowInTaskbar = $true", script)
                self.assertIn("$dialog.ShowDialog($owner)", script)
                self.assertNotIn(win_path, script)
                if "SaveFileDialog" in script:
                    self.assertIn("$dialog.OverwritePrompt = $false", script)
                    value = win_path + "\\state"
                else:
                    self.assertIn("FolderBrowserDialog", script)
                    value = win_path
                return subprocess.CompletedProcess(argv, 0, b"PARSYNC_PATH:" + base64.b64encode(value.encode("utf-8")) + b"\r\n", b"")
            self.assertEqual(argv[:2], ["wslpath", "-u"])
            self.assertIn(argv[2], (win_path, win_path + "\\state"))
            linux = manifest_path if argv[2].endswith("\\state") else selected
            return subprocess.CompletedProcess(argv, 0, os.fsencode(linux) + b"\n", b"")

        self.click(self.app.preview_button)
        with patch("sync_gui.windows_picker_available", return_value=True):
            with patch("sync_gui.subprocess.run", side_effect=process):
                self.app.browse_buttons[0].invoke()
                self.assertTrue(self.app.busy)
                self.assertEqual(str(self.app.preview_button.cget("state")), "disabled")
                self.wait()
                self.assertEqual(self.app.vars[0].get(), str(selected))
                self.assertIsNone(self.app.preview)
                self.click(self.app.browse_buttons[1])
                self.assertEqual(self.app.vars[1].get(), str(selected))
                self.click(self.app.browse_buttons[2])
                self.assertEqual(self.app.vars[2].get(), str(manifest_path))
                self.assertFalse(manifest_path.exists())
            self.assertEqual(len(observed), 6)
            old = self.app.vars[0].get()
            with patch("sync_gui.subprocess.run", return_value=subprocess.CompletedProcess([], 0, b"PARSYNC_CANCEL\r\n", b"")):
                with patch("sync_gui.filedialog.askdirectory") as fallback:
                    self.click(self.app.browse_buttons[0])
                    fallback.assert_not_called()
            self.assertEqual(self.app.vars[0].get(), old)
            with patch("sync_gui.subprocess.run", side_effect=OSError("interop unavailable")):
                with patch("sync_gui.messagebox.showwarning") as warning:
                    with patch("sync_gui.filedialog.askdirectory", return_value=str(self.src)):
                        self.click(self.app.browse_buttons[0])
                    warning.assert_called_once()
            self.assertEqual(self.app.vars[0].get(), str(self.src))
        with patch.dict(os.environ, {"WSL_DISTRO_NAME": "Ubuntu"}):
            self.assertEqual(sync_gui.windows_to_linux(r"\\wsl.localhost\Ubuntu\home\test"), "/home/test")
            self.assertEqual(sync_gui.windows_to_linux(r"\\wsl$\Ubuntu"), "/")
            with self.assertRaises(ValueError):
                sync_gui.windows_to_linux(r"\\wsl.localhost\Other\home\test")

    def test_picker_cancel_late_result(self):
        self.click(self.app.preview_button)
        old = self.app.vars[0].get()
        old_preview = self.app.preview
        with patch("sync_gui.windows_picker_available", return_value=True):
            with patch("sync_gui.windows_pick", side_effect=lambda _: (time.sleep(.2), "/late")[1]):
                self.app.browse_buttons[0].invoke()
                self.assertTrue(self.app.busy)
                self.assertEqual(str(self.app.cancel_button.cget("state")), "normal")
                self.app.cancel_button.invoke()
                self.assertFalse(self.app.busy)
                self.assertTrue(self.app.windows_disabled)
                self.assertEqual(self.app.preview, old_preview)
                until = time.monotonic() + .3
                while time.monotonic() < until:
                    self.root.update()
                    time.sleep(.005)
                self.assertEqual(self.app.vars[0].get(), old)
                self.assertFalse(self.app.busy)
            with patch("sync_gui.filedialog.askdirectory", return_value="") as fallback:
                self.click(self.app.browse_buttons[0])
                fallback.assert_called_once()

    def test_picker_timeout(self):
        with patch("sync_gui.windows_picker_available", return_value=True):
            with patch("sync_gui.windows_pick", side_effect=subprocess.TimeoutExpired("powershell.exe", 120)):
                with patch("sync_gui.messagebox.showwarning") as warning:
                    with patch("sync_gui.filedialog.askdirectory", return_value="") as fallback:
                        self.click(self.app.browse_buttons[0])
                        fallback.assert_called_once()
                    warning.assert_called_once()
        self.assertFalse(self.app.busy)
        self.assertTrue(self.app.windows_disabled)

    def test_picker_detection(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch("sync_gui.platform.release", return_value="6.6.87.2-microsoft-standard-WSL2"):
                with patch("sync_gui.shutil.which", return_value="/available"):
                    self.assertTrue(sync_gui.windows_picker_available())
                with patch("sync_gui.shutil.which", return_value=None):
                    self.assertFalse(sync_gui.windows_picker_available())
            with patch("sync_gui.platform.release", return_value="6.8.0-generic"):
                self.assertFalse(sync_gui.windows_picker_available())

    def test_real_apply_failure(self):
        (self.src / "first").write_bytes(b"first")
        self.click(self.app.preview_button)
        self.assertFalse(self.state.exists())
        self.click(self.app.apply_button)
        self.assertEqual(tree(self.dst), {})
        # Deliberate violation of the stable-state precondition to exercise
        # the actual backend's failure after a successful re-preview.
        self.state.write_bytes(b"broken")
        self.click(self.app.confirm_button)
        self.assertNotEqual(self.calls[-1]["code"], 0)
        self.assertIn("partially changed", self.app.status.get())
        self.assertEqual(str(self.app.apply_button.cget("state")), "disabled")
        self.assertEqual(tree(self.dst), {})
        self.assertEqual(self.state.read_bytes(), b"broken")
        self.state.unlink()
        self.click(self.app.preview_button)
        self.click(self.app.apply_button)
        self.click(self.app.confirm_button)
        self.assertEqual(tree(self.dst), tree(self.src))
        self.assertEqual(self.state.read_bytes(), manifest(self.src, self.dst, tree(self.src)))

    def test_worker_and_failure(self):
        def fake(config, apply):
            time.sleep(.20)
            return (1, b"", b"failure", .20) if apply else (0, b"copy\t61\n", b"", .20)
        self.app.runner = fake
        self.app.preview_button.invoke()
        self.app.preview_button.invoke()  # disabled; must not start overlapping work
        start = time.monotonic()
        self.assertTrue(self.app.busy)
        self.assertEqual(str(self.app.entries[0].cget("state")), "disabled")
        self.assertEqual(str(self.app.preview_button.cget("state")), "disabled")
        tick = []
        self.root.after(10, lambda: tick.append(True))
        while not tick:
            self.root.update()
            self.assertLess(time.monotonic() - start, .15)
        self.wait()
        self.click(self.app.apply_button)
        self.app.confirm_button.invoke()
        self.root.tk.call(self.root.protocol("WM_DELETE_WINDOW"))
        self.assertTrue(self.root.winfo_exists())
        self.assertIn("Close blocked", self.app.status.get())
        self.wait()
        self.assertIn("partially changed", self.app.status.get())
        self.assertIn("exit 1", self.app.log.get("1.0", "end"))
        self.app.runner = lambda *_: (0, b"copy\tFF\n", b"", .01)
        self.click(self.app.preview_button)
        self.assertIn("Invalid preview", self.app.status.get())
        self.assertEqual(str(self.app.apply_button.cget("state")), "disabled")
        for bad in (b"copy\t61", b"bad\t61\n", b"copy\t2f\n", b"copy\t61\ncopy\t61\n", b"copy\t6\n"):
            with self.assertRaises(ValueError):
                decode_plan(bad)


if __name__ == "__main__":
    unittest.main(verbosity=2)
