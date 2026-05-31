"""CustomTkinter user interface for the smart number search app."""
from __future__ import annotations

import csv
import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import List

import customtkinter as ctk

from models import SearchResult
from search_engine import SearchEngine

APP_TITLE = "Smart Number Search"
DEFAULT_PATTERN_HINT = "2015549SEC743"

class App(ctk.CTk):
    """Main application window."""

    def __init__(self) -> None:
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title(APP_TITLE)
        self.geometry("1150x720")
        self.minsize(900, 600)

        self.engine = SearchEngine()
        self.current_results: List[SearchResult] = []

        self._build_ui()
        self._apply_tree_style()

    # ------------------------------------------------------------------ #
    # Layout
    # ------------------------------------------------------------------ #
    def _build_ui(self) -> None:
        # ---- Top bar : file controls ---- #
        top = ctk.CTkFrame(self)
        top.pack(fill="x", padx=12, pady=(12, 6))

        self.load_btn = ctk.CTkButton(
            top, text="Load File", command=self.on_load_file, width=130
        )
        self.load_btn.pack(side="left", padx=6, pady=8)

        self.file_label = ctk.CTkLabel(
            top, text="No file loaded.", anchor="w"
        )
        self.file_label.pack(side="left", padx=10, fill="x", expand=True)

        self.theme_btn = ctk.CTkButton(
            top, text="Toggle Theme", command=self.on_toggle_theme, width=140
        )
        self.theme_btn.pack(side="right", padx=6, pady=8)

        # ---- Pattern input ---- #
        mid = ctk.CTkFrame(self)
        mid.pack(fill="x", padx=12, pady=6)

        ctk.CTkLabel(
            mid,
            text="Patterns (one per line — use SEC for 3 unknown digits):",
            anchor="w",
        ).pack(fill="x", padx=8, pady=(8, 0))

        self.pattern_text = ctk.CTkTextbox(mid, height=90)
        self.pattern_text.pack(fill="x", padx=8, pady=8)
        self.pattern_text.insert("1.0", DEFAULT_PATTERN_HINT)

        controls = ctk.CTkFrame(mid, fg_color="transparent")
        controls.pack(fill="x", padx=8, pady=(0, 8))

        self.search_btn = ctk.CTkButton(
            controls, text="Search", command=self.on_search, width=130
        )
        self.search_btn.pack(side="left", padx=4)

        self.export_btn = ctk.CTkButton(
            controls, text="Export CSV", command=self.on_export_csv, width=130
        )
        self.export_btn.pack(side="left", padx=4)

        self.copy_btn = ctk.CTkButton(
            controls,
            text="Copy Selected",
            command=self.on_copy_selected,
            width=140,
        )
        self.copy_btn.pack(side="left", padx=4)

        self.clear_btn = ctk.CTkButton(
            controls,
            text="Clear Results",
            command=self.on_clear_results,
            width=130,
            fg_color="#7a3838",
            hover_color="#a14545",
        )
        self.clear_btn.pack(side="left", padx=4)

        self.count_label = ctk.CTkLabel(controls, text="Results: 0")
        self.count_label.pack(side="right", padx=10)

        # ---- Results table ---- #
        table_frame = ctk.CTkFrame(self)
        table_frame.pack(fill="both", expand=True, padx=12, pady=6)

        cols = ("idx", "pattern", "number", "similarity", "type")
        headings = ("#", "Pattern", "Number", "Similarity", "Type")
        widths = (60, 220, 260, 140, 120)

        self.tree = ttk.Treeview(
            table_frame, columns=cols, show="headings", selectmode="extended"
        )
        for col, head, w in zip(cols, headings, widths):
            self.tree.heading(col, text=head)
            anchor = "center" if col != "number" and col != "pattern" else "w"
            self.tree.column(col, width=w, anchor=anchor, stretch=True)

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
        vsb.pack(side="right", fill="y", padx=(0, 8), pady=8)

        # Tag rows by kind so the table is easy to scan visually.
        self.tree.tag_configure("exact", background="#1e3a1e", foreground="#d6ffd6")
        self.tree.tag_configure("similar", background="#3a2f1e", foreground="#ffe9c2")

        # Double-click copies the selected number.
        self.tree.bind("<Double-1>", lambda _e: self.on_copy_selected())

        # ---- Status bar ---- #
        self.status_var = tk.StringVar(value="Ready.")
        status_bar = ctk.CTkLabel(
            self,
            textvariable=self.status_var,
            anchor="w",
            height=24,
            corner_radius=0,
        )
        status_bar.pack(fill="x", padx=0, pady=(0, 0), side="bottom")

    # ------------------------------------------------------------------ #
    # Theming
    # ------------------------------------------------------------------ #
    def _apply_tree_style(self) -> None:
        """Make the ttk Treeview match the current CustomTkinter mode."""
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        if ctk.get_appearance_mode() == "Dark":
            bg = "#2b2b2b"
            field = "#242424"
            fg = "#f0f0f0"
            heading_bg = "#1f6aa5"
            sel = "#144870"
        else:
            bg = "#ffffff"
            field = "#fafafa"
            fg = "#1a1a1a"
            heading_bg = "#3a7ebf"
            sel = "#cfe5ff"

        style.configure(
            "Treeview",
            background=bg,
            fieldbackground=field,
            foreground=fg,
            rowheight=26,
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            background=heading_bg,
            foreground="white",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
        )
        style.map(
            "Treeview",
            background=[("selected", sel)],
            foreground=[("selected", fg)],
        )

    def on_toggle_theme(self) -> None:
        new_mode = "Light" if ctk.get_appearance_mode() == "Dark" else "Dark"
        ctk.set_appearance_mode(new_mode)
        self._apply_tree_style()
        self.set_status(f"Theme switched to {new_mode}.")

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def set_status(self, text: str) -> None:
        self.status_var.set(text)

    def _set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        for btn in (self.load_btn, self.search_btn, self.export_btn):
            btn.configure(state=state)

    # ------------------------------------------------------------------ #
    # Actions: Load file
    # ------------------------------------------------------------------ #
    def on_load_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Select a TXT file",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if not path:
            return

        self._set_busy(True)
        self.set_status(f"Loading {os.path.basename(path)} ...")

        def progress(ratio: float, count: int) -> None:
            # Marshal back to the UI thread.
            self.after(
                0,
                lambda r=ratio, c=count: self.set_status(
                    f"Loading... {int(r * 100)}%  ({c:,} numbers)"
                ),
            )

        def worker() -> None:
            try:
                count = self.engine.load_file(path, progress_cb=progress)
                self.after(0, lambda: self._on_load_done(path, count))
            except Exception as exc:  # noqa: BLE001
                self.after(
                    0,
                    lambda e=exc: (
                        messagebox.showerror("Load error", str(e)),
                        self.set_status("Load failed."),
                        self._set_busy(False),
                    ),
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_load_done(self, path: str, count: int) -> None:
        self.file_label.configure(text=f"{path}   —   {count:,} numbers loaded")
        self.set_status(f"Loaded {count:,} numbers from {os.path.basename(path)}.")
        self._set_busy(False)

    # ------------------------------------------------------------------ #
    # Actions: Search
    # ------------------------------------------------------------------ #
    def on_search(self) -> None:
        if not self.engine.is_loaded():
            messagebox.showwarning(APP_TITLE, "Please load a TXT file first.")
            return

        raw = self.pattern_text.get("1.0", "end").strip()
        if not raw:
            messagebox.showinfo(APP_TITLE, "Enter at least one pattern.")
            return

        patterns = [line.strip() for line in raw.splitlines() if line.strip()]
        if not patterns:
            return

        self._set_busy(True)
        self.set_status(f"Searching {len(patterns)} pattern(s)...")

        def worker() -> None:
            report = self.engine.search_many(patterns, top_n=10)
            self.after(0, lambda: self._on_search_done(report))

        threading.Thread(target=worker, daemon=True).start()

    def _on_search_done(self, report) -> None:
        self.current_results = report.results
        for row in self.tree.get_children():
            self.tree.delete(row)

        for i, r in enumerate(report.results, start=1):
            tag = "exact" if r.is_exact else "similar"
            self.tree.insert(
                "",
                "end",
                values=(i, r.pattern, r.number, r.similarity_pct, r.kind),
                tags=(tag,),
            )

        self.count_label.configure(text=f"Results: {len(report.results)}")
        exact_count = sum(1 for r in report.results if r.is_exact)
        similar_count = len(report.results) - exact_count
        self.set_status(
            f"Done in {report.elapsed_ms:.1f} ms — "
            f"{exact_count} exact, {similar_count} similar."
        )
        self._set_busy(False)

    # ------------------------------------------------------------------ #
    # Actions: Export / copy / clear
    # ------------------------------------------------------------------ #
    def on_export_csv(self) -> None:
        if not self.current_results:
            messagebox.showinfo(APP_TITLE, "No results to export.")
            return

        path = filedialog.asksaveasfilename(
            title="Export results to CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="search_results.csv",
        )
        if not path:
            return

        try:
            with open(path, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["#", "Pattern", "Number", "Similarity", "Type"])
                for i, r in enumerate(self.current_results, start=1):
                    w.writerow([i, r.pattern, r.number, r.similarity_pct, r.kind])
            self.set_status(f"Exported {len(self.current_results)} rows to {path}.")
        except OSError as exc:
            messagebox.showerror("Export error", str(exc))

    def on_copy_selected(self) -> None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo(APP_TITLE, "Select one or more rows first.")
            return

        numbers = []
        for iid in sel:
            values = self.tree.item(iid, "values")
            # column order: idx, pattern, number, similarity, type
            if len(values) >= 3:
                numbers.append(str(values[2]))

        if not numbers:
            return

        payload = "
".join(numbers)
        self.clipboard_clear()
        self.clipboard_append(payload)
        self.update()  # ensure clipboard persists after window closes
        self.set_status(f"Copied {len(numbers)} number(s) to clipboard.")

    def on_clear_results(self) -> None:
        self.current_results = []
        for row in self.tree.get_children():
            self.tree.delete(row)
        self.count_label.configure(text="Results: 0")
        self.set_status("Results cleared.")
