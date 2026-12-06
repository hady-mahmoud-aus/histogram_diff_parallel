# Desktop interface

Linux/POSIX (including a WSL-oriented picker option); Python 3 with Tkinter, plus the existing backend dependencies (see ../README.md). From the repository root:

```sh
make -C directory_sync
python3 directory_sync/gui/sync_gui.py
xvfb-run -a python3 directory_sync/gui/test_gui.py evidence/m7-5
```

Tests also require Xvfb, xauth and ImageMagick (screenshots). Select two existing disjoint roots. The GUI automatically selects a persistent manifest for each ordered canonical source–destination pair under `$XDG_STATE_HOME/parsync/manifests` (default `~/.local/state/parsync/manifests`). Preview may create the state directory, but the backend publishes the manifest only on successful apply. Enable **Custom state file** to reuse an existing manifest or select an external location if automatic state overlaps either root. Its parent must exist. Automatic and custom state are not migrated or merged. Threads: 2/4/8 or Max (N) when N > 1, the logical CPU count visible to the process at startup (affinity-aware on Linux). One-thread OpenMP remains available via the CLI for experiments; use Serial in the GUI for single-thread operation. Max requests N OpenMP threads; actual team size may be limited by runtime/resource constraints. Preview, review the plan/version events, Apply, then confirm the deletion count and destination. Each apply requires a fresh preview; a changed re-preview blocks apply. Paths in plans are escaped byte literals.

On WSL with Windows interoperability enabled, Browse launches native Windows PowerShell file/folder dialogs and translates selected paths using `wslpath` (or the current distribution's WSL UNC path). Windows dialogs have a topmost taskbar-visible owner. If hidden, use Alt+Tab; Cancel restores the app and switches further Browse operations to Linux dialogs for that session. The Windows process has a two-minute timeout. A cancelled dialog may remain open until closed or the process times out. Linux Tk dialogs remain the fallback. The picker does not create or overwrite the manifest. Requires `powershell.exe` and `wslpath` on PATH; native Windows/WSL dialog execution is not verified by Linux CI. Windows-mounted filesystem behavior is not independently validated.

Keep trees/state stable; preview/re-preview/confirmation/apply are not atomic, and identical plans do not prove identical bytes. A failed apply may partially modify destination; no rollback. Do not force-close during apply. GUI wall readings cover CLI invocations only, not benchmark results. No backend changes.
