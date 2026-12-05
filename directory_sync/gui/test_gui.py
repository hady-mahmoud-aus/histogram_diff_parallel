"""Real Tk controls and independent byte-level backend checks."""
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
from sync_gui import SyncApp, command, decode_plan, execute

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

    def test_end_to_end(self):
        self.assertEqual(tuple(v.get() for v in self.app.vars[3:]), ("parallel", "4", "dynamic,1"))
        for mode, threads, schedule in (("serial", "4", "dynamic,1"), ("parallel", "1", "static"), ("parallel", "4", "static"), ("parallel", "1", "dynamic,1"), ("parallel", "4", "dynamic,1")):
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
