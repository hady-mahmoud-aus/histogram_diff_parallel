# Desktop interface

Linux/POSIX; Python 3 with Tkinter, plus the existing backend dependencies (see ../README.md). From the repository root:

```sh
make -C directory_sync
python3 directory_sync/gui/sync_gui.py
xvfb-run -a python3 directory_sync/gui/test_gui.py evidence/m7-5
```

Tests also require Xvfb, xauth and ImageMagick (screenshots). Select existing disjoint roots and an external manifest (existing parent). Preview, review the plan/version events, Apply, then confirm the deletion count and destination. Each apply requires a fresh preview; a changed re-preview blocks apply. Paths in plans are escaped byte literals.

Keep trees/state stable; preview/re-preview/confirmation/apply are not atomic, and identical plans do not prove identical bytes. A failed apply may partially modify destination; no rollback. Do not force-close during apply. GUI wall readings cover CLI invocations only, not benchmark results. No backend changes.
