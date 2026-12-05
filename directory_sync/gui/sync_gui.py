"""Tk wrapper for the existing POSIX parsync CLIs."""
import os
import queue
import re
import subprocess
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

BACKENDS = Path(__file__).resolve().parent.parent
WARNING = ("Keep source, destination and manifest stable throughout preview/apply. "
           "Preview and apply are not atomic; a failed apply may leave partial changes.")

GROUPS = ({"mkdir", "copy", "update", "skip"}, {"delete", "rmdir"},
          {"version-new", "version-changed", "version-removed"})


def decode_plan(raw):
    if raw and not raw.endswith(b"\n"):
        raise ValueError("missing final LF")
    result = []
    phase = 0
    last = None
    for line in raw.split(b"\n")[:-1]:
        match = re.fullmatch(rb"([a-z-]+)\t([0-9a-f]+)", line)
        if not match or len(match[2]) % 2:
            raise ValueError("malformed plan record")
        op = match[1].decode("ascii")
        group = next((i for i, ops in enumerate(GROUPS) if op in ops), -1)
        path = bytes.fromhex(match[2].decode("ascii"))
        if (group < phase or not path or len(path) > 4095 or b"\0" in path
                or len(path.split(b"/")) > 128
                or any(p in (b"", b".", b"..") for p in path.split(b"/"))):
            raise ValueError("invalid operation, path or phase")
        if group != phase:
            phase, last = group, None
        if last is not None and not (path < last if phase == 1 else path > last):
            raise ValueError("unordered or duplicate path")
        last = path
        result.append((op, path))
    return result


def escaped(path):
    # ASCII-only, reversible byte representation (including controls/backslashes).
    return repr(path)


def command(config, apply=False):
    source, dest, state, mode, threads, schedule = config
    argv = [str(BACKENDS / ("parsync" if mode == "serial" else "parsync-omp")),
            source, dest, "--manifest", state]
    if apply:
        argv.append("--apply")
    env = os.environ.copy()
    if mode == "parallel":
        env.update(OMP_NUM_THREADS=threads, OMP_SCHEDULE=schedule,
                   OMP_DYNAMIC="FALSE", OMP_MAX_ACTIVE_LEVELS="1")
    return argv, env


def execute(config, apply=False):
    argv, env = command(config, apply)
    start = time.perf_counter()
    try:
        p = subprocess.run(argv, env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, check=False)
        return p.returncode, p.stdout, p.stderr, time.perf_counter() - start
    except (OSError, ValueError) as exc:
        return None, b"", str(exc).encode("utf-8", "backslashreplace"), time.perf_counter() - start


class SyncApp:
    def __init__(self, root, runner=execute):
        self.root, self.runner = root, runner
        self.results = queue.Queue()
        self.busy = False
        self.preview = None
        self.pending = None
        self.vars = [tk.StringVar(root, value=v) for v in ("", "", "", "parallel", "4", "dynamic,1")]
        self.controls, self.entries, self.browse_buttons = [], [], []
        root.title("Directory synchronization")
        root.geometry("950x700")
        root.minsize(700, 500)
        panel = ttk.Frame(root, padding=12)
        panel.pack(fill="both", expand=True)
        panel.columnconfigure(1, weight=1)
        panel.rowconfigure(7, weight=3)
        panel.rowconfigure(9, weight=2)
        for i, label in enumerate(("Source", "Destination", "External manifest")):
            ttk.Label(panel, text=label).grid(row=i, column=0, sticky="w", pady=3)
            entry = ttk.Entry(panel, textvariable=self.vars[i])
            entry.grid(row=i, column=1, sticky="ew", padx=8)
            browse = ttk.Button(panel, text="Browse", command=lambda j=i: self.browse(j))
            browse.grid(row=i, column=2)
            self.entries.append(entry)
            self.browse_buttons.append(browse)
            self.controls.extend((entry, browse))
        options = ttk.Frame(panel)
        options.grid(row=3, column=0, columnspan=3, sticky="w", pady=6)
        self.selectors = []
        for i, label, values in ((3, "Mode", ("serial", "parallel")),
                                  (4, "Threads", ("1", "2", "4", "8")),
                                  (5, "Schedule", ("static", "dynamic,1"))):
            ttk.Label(options, text=label).pack(side="left", padx=(0, 4))
            cb = ttk.Combobox(options, textvariable=self.vars[i], values=values,
                              state="readonly", width=12)
            cb.pack(side="left", padx=(0, 14))
            self.selectors.append(cb)
        ttk.Label(panel, text=WARNING, wraplength=650).grid(row=4, column=0, columnspan=3, sticky="w")
        buttons = ttk.Frame(panel)
        buttons.grid(row=5, column=0, columnspan=3, sticky="ew", pady=6)
        self.preview_button = ttk.Button(buttons, text="Preview", command=self.start_preview)
        self.apply_button = ttk.Button(buttons, text="Apply", command=self.start_apply)
        self.confirm_button = ttk.Button(buttons, text="Confirm apply", command=self.confirm)
        self.cancel_button = ttk.Button(buttons, text="Cancel", command=self.cancel)
        for b in (self.preview_button, self.apply_button, self.confirm_button, self.cancel_button):
            b.pack(side="left", padx=(0, 8))
        self.status = tk.StringVar(root, value="Select roots and manifest, then preview.")
        ttk.Label(panel, textvariable=self.status, wraplength=650).grid(row=6, column=0, columnspan=3, sticky="w")
        self.plan = self.textbox(panel, 7)
        ttk.Label(panel, text="CLI diagnostics / wall time").grid(row=8, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self.log = self.textbox(panel, 9)
        for v in self.vars:
            v.trace_add("write", self.changed)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()

    @staticmethod
    def textbox(parent, row):
        frame = ttk.Frame(parent)
        frame.grid(row=row, column=0, columnspan=3, sticky="nsew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        text = tk.Text(frame, height=7, wrap="none", state="disabled")
        text.grid(row=0, column=0, sticky="nsew")
        for orient, setter, view, r, c in (("vertical", "yscrollcommand", text.yview, 0, 1),
                                          ("horizontal", "xscrollcommand", text.xview, 1, 0)):
            bar = ttk.Scrollbar(frame, orient=orient, command=view)
            bar.grid(row=r, column=c, sticky="ns" if c else "ew")
            text.configure(**{setter: bar.set})
        return text

    @staticmethod
    def write(widget, content, append=False):
        widget.configure(state="normal")
        if not append:
            widget.delete("1.0", "end")
        widget.insert("end", content)
        widget.see("end" if append else "1.0")
        widget.configure(state="disabled")

    def browse(self, i):
        if self.busy:
            return
        path = (filedialog.asksaveasfilename(confirmoverwrite=False) if i == 2
                else filedialog.askdirectory(mustexist=True))
        if path:
            self.vars[i].set(path)

    def config(self):
        values = tuple(v.get() for v in self.vars)
        if not all(values[:3]):
            raise ValueError("All three paths are required.")
        return tuple(os.path.join(os.getcwd(), p) for p in values[:3]) + values[3:]

    def changed(self, *_):
        self.preview = None
        if not self.busy:
            self.write(self.plan, "")
            self.status.set("Configuration changed; preview required.")
        self.refresh()

    def refresh(self):
        for c in self.controls:
            c.configure(state="disabled" if self.busy else "normal")
        for i, c in enumerate(self.selectors):
            disabled = self.busy or (i > 0 and self.vars[3].get() == "serial")
            c.configure(state="disabled" if disabled else "readonly")
        self.preview_button.configure(state="disabled" if self.busy else "normal")
        self.apply_button.configure(state="normal" if self.preview and not self.busy else "disabled")
        for b in (self.confirm_button, self.cancel_button):
            b.configure(state="normal" if self.pending else "disabled")

    def close(self):
        if self.pending:
            # Preserve the visible destination and deletion count.
            return
        if self.busy:
            self.status.set("Close blocked while an operation is running.")
        else:
            self.root.destroy()

    def start_preview(self):
        if self.busy:
            return
        self.preview = None
        self.write(self.plan, "")
        self.write(self.log, "")
        try:
            config = self.config()
        except ValueError as exc:
            self.status.set(str(exc))
            self.refresh()
            return
        self.launch("preview", config)

    def start_apply(self):
        if self.busy or not self.preview:
            return
        config, raw = self.preview
        self.preview = None
        if self.config() != config:
            self.status.set("Configuration changed; preview required.")
            self.refresh()
            return
        self.launch("re-preview", config, raw)

    def launch(self, stage, config, expected=None):
        self.busy = True
        self.status.set(stage + " running...")
        self.refresh()

        def work():
            try:
                result = self.runner(config, stage == "apply")
            except Exception as exc:
                result = None, b"", repr(exc).encode("utf-8", "backslashreplace"), 0.0
            self.results.put((stage, config, expected, result))

        threading.Thread(target=work, daemon=True).start()
        self.root.after(20, self.poll)

    def poll(self):
        try:
            stage, config, expected, (code, raw, err, elapsed) = self.results.get_nowait()
        except queue.Empty:
            self.root.after(20, self.poll)
            return
        diagnostics = err.decode("utf-8", "backslashreplace")
        # Escape controls except line breaks and tabs, including unusual diagnostics.
        diagnostics = "".join(c if c in "\n\t" or c.isprintable() else ascii(c)[1:-1] for c in diagnostics)
        self.write(self.log, f"{stage}: exit {code if code is not None else 'not started'}; "
                   f"CLI wall {elapsed:.6f} s\n{diagnostics}\n", append=True)
        self.busy = False
        self.preview = None
        if code != 0:
            self.status.set("Apply failed; destination may be partially changed. Fresh preview required."
                            if stage == "apply" else "Preview failed; apply blocked.")
        else:
            try:
                records = decode_plan(raw)
            except ValueError as exc:
                self.status.set(f"Invalid {stage} output: {exc}; "
                                + ("destination may be changed." if stage == "apply" else "apply blocked."))
            else:
                actions = [f"{op:16} {escaped(path)}" for op, path in records if op in GROUPS[0] | GROUPS[1]]
                versions = [f"{op:16} {escaped(path)}" for op, path in records if op in GROUPS[2]]
                self.write(self.plan, "FILE SYSTEM PLAN\n" + "\n".join(actions)
                           + "\n\nVERSION EVENTS (relative to manifest)\n" + "\n".join(versions))
                if stage == "apply":
                    self.status.set("Apply succeeded. Fresh preview required."
                                    if raw == expected else "Apply succeeded but plan differed; inspect destination and manifest.")
                elif config != self.config():
                    self.status.set("Configuration changed; preview required.")
                elif stage == "preview":
                    self.preview = config, raw
                    self.status.set("Preview successful. Review plan before Apply.")
                elif raw != expected:
                    self.status.set("Plan changed. Review new plan and run Preview again; nothing applied.")
                else:
                    deletions = sum(op in GROUPS[1] for op, _ in records)
                    self.pending = config, raw
                    self.busy = True
                    self.status.set(f"Confirm apply: {deletions} delete/rmdir entries in destination "
                                    f"{escaped(os.fsencode(config[1]))}. {WARNING}")
        self.refresh()

    def cancel(self):
        if self.pending:
            self.pending = None
            self.busy = False
            self.status.set("Cancelled; nothing applied. Fresh preview required.")
            self.refresh()

    def confirm(self):
        if not self.pending:
            return
        config, raw = self.pending
        self.pending = None
        if config != self.config():
            self.busy = False
            self.status.set("Configuration changed; preview required.")
            self.refresh()
            return
        self.launch("apply", config, raw)


if __name__ == "__main__":
    window = tk.Tk()
    SyncApp(window)
    window.mainloop()
