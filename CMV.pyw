"""
Correlation Matrix Visualizer v2.0
Interactive desktop tool for exploring CSV datasets through:
- Correlation heatmaps (Pearson / Spearman / Kendall, locked [-1, 1] scale)
- Correlation network graphs (configurable |r| threshold, signed edge styling)
- Scatter plot matrices (Seaborn pairplot with optional hue grouping)
"""

from __future__ import annotations

import csv
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

# Verify required third-party dependencies with a GUI dialog (visible even in .pyw)
_MISSING_LIBS: list[str] = []
try:
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
except ImportError:
    _MISSING_LIBS.append("matplotlib")

try:
    import networkx as nx
except ImportError:
    _MISSING_LIBS.append("networkx")

try:
    import numpy as np
except ImportError:
    _MISSING_LIBS.append("numpy")

try:
    import pandas as pd
except ImportError:
    _MISSING_LIBS.append("pandas")

try:
    import seaborn as sns
except ImportError:
    _MISSING_LIBS.append("seaborn")

if _MISSING_LIBS:
    _err_root = tk.Tk()
    _err_root.withdraw()
    _missing_str = ", ".join(_MISSING_LIBS)
    _install_cmd = "pip install " + " ".join(_MISSING_LIBS)
    messagebox.showerror(
        "Missing Libraries",
        f"Correlation Matrix Visualizer v2.0 requires the following libraries:\n"
        f"{_missing_str}\n\n"
        f"Install them using:\n{_install_cmd}",
    )
    _err_root.destroy()
    raise SystemExit(1)


# =============================================================================
# Constants & configuration
# =============================================================================

APP_TITLE = "Correlation Matrix Visualizer v2.0"
MAX_PREVIEW_ROWS = 100
MAX_CELL_CHARS = 48
PAIRPLOT_WARN_THRESHOLD = 10

CORR_METHODS = ["pearson", "spearman", "kendall"]

DELIMITER_OPTIONS: dict[str, str | None] = {
    "Auto": None,
    "Comma (,)": ",",
    "Semicolon (;)": ";",
    "Tab (\\t)": "\t",
    "Pipe (|)": "|",
}

DECIMAL_OPTIONS = [".", ","]

DIVERGING_CMAPS = ["coolwarm", "vlag", "RdBu_r", "Spectral", "BrBG"]
SEQUENTIAL_CMAPS = ["viridis", "Blues", "Greens", "Oranges", "Reds", "Purples"]
ALL_CMAPS = DIVERGING_CMAPS + SEQUENTIAL_CMAPS

FIGURE_SIZES: dict[str, tuple[int, int]] = {
    "Small (6x4)": (6, 4),
    "Normal (8x6)": (8, 6),
    "Large (10x8)": (10, 8),
    "Extra Large (12x10)": (12, 10),
}

LINE_WIDTHS: dict[str, float] = {
    "None (0.0)": 0.0,
    "Thin (0.2)": 0.2,
    "Normal (0.5)": 0.5,
    "Wide (1.0)": 1.0,
    "Widest (1.5)": 1.5,
}

NODE_COLORS: dict[str, str] = {
    "Skyblue": "skyblue",
    "Steelblue": "steelblue",
    "Green": "mediumseagreen",
    "Orange": "sandybrown",
    "Red": "indianred",
    "Purple": "mediumpurple",
    "Gold": "gold",
}

PAIRPLOT_KINDS = ["scatter", "kde", "reg", "hist"]


# =============================================================================
# Data loading & correlation helpers
# =============================================================================

def detect_csv_delimiter(filepath: Path, encoding: str) -> str:
    """Detect the CSV delimiter from a file sample, defaulting to comma."""
    try:
        with open(filepath, "r", encoding=encoding, newline="") as f:
            sample = f.read(8192)
        if not sample.strip():
            return ","
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        return dialect.delimiter
    except (csv.Error, OSError):
        return ","


def read_csv_smart(
    filepath: Path,
    delimiter: str | None = None,
    decimal: str = ".",
) -> tuple[pd.DataFrame, str, str]:
    """
    Load a CSV file with UTF-8/Latin-1 fallback and optional auto-detected delimiter.
    Returns (dataframe, used_encoding, used_delimiter).
    """
    encodings = ["utf-8-sig", "utf-8", "cp1252", "latin-1"]
    last_error: Exception | None = None

    for encoding in encodings:
        try:
            used_sep = (
                delimiter
                if delimiter is not None
                else detect_csv_delimiter(filepath, encoding)
            )
            df = pd.read_csv(
                filepath,
                sep=used_sep,
                decimal=decimal,
                encoding=encoding,
            )
            return df, encoding, used_sep
        except UnicodeDecodeError as exc:
            last_error = exc
            continue

    raise ValueError(f"Could not decode file with supported encodings: {last_error}")


def compute_correlation(df: pd.DataFrame, method: str = "pearson") -> pd.DataFrame:
    """Compute a numeric-only correlation matrix and validate minimum column count."""
    numeric_df = df.select_dtypes(include="number")
    if numeric_df.shape[1] < 2:
        raise ValueError(
            "At least 2 numeric columns are required to compute a correlation matrix.\n"
            f"Currently available numeric columns: {numeric_df.shape[1]}."
        )
    corr = numeric_df.corr(method=method, numeric_only=True)
    # Drop columns whose correlations are entirely NaN (e.g., constant columns)
    if corr.isna().all().all():
        raise ValueError(
            "Correlation matrix contains only NaN values (columns may be constant or empty)."
        )
    return corr


# =============================================================================
# Main application
# =============================================================================

class CorrelationMatrixVisualizerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("980x720")
        self.root.minsize(860, 620)

        # In-memory transparent 1x1 icon (no %TEMP% file leak, cross-platform)
        self._icon_img = tk.PhotoImage(width=1, height=1)
        self.root.iconphoto(True, self._icon_img)

        # Dataset state
        self._filepath: Path | None = None
        self._raw_df: pd.DataFrame | None = None
        self._df: pd.DataFrame | None = None
        self._used_encoding: str = ""
        self._used_delimiter: str = ""

        # CSV import variables
        self._delimiter_var = tk.StringVar(value="Auto")
        self._decimal_var = tk.StringVar(value=".")
        self._corr_method_var = tk.StringVar(value="pearson")

        # Heatmap variables
        self._hm_title_var = tk.StringVar(value="")
        self._hm_cmap_var = tk.StringVar(value="coolwarm")
        self._hm_size_var = tk.StringVar(value="Normal (8x6)")
        self._hm_linewidth_var = tk.StringVar(value="Normal (0.5)")
        self._hm_annot_var = tk.BooleanVar(value=True)
        self._hm_cbar_var = tk.BooleanVar(value=True)
        self._hm_lock_scale_var = tk.BooleanVar(value=True)
        self._hm_mask_upper_var = tk.BooleanVar(value=False)

        # Network diagram variables
        self._net_color_var = tk.StringVar(value="Skyblue")
        self._net_threshold_var = tk.DoubleVar(value=0.50)
        self._net_node_size_var = tk.IntVar(value=1500)
        self._net_font_size_var = tk.IntVar(value=10)
        self._net_seed_var = tk.IntVar(value=42)
        self._net_show_labels_var = tk.BooleanVar(value=True)
        self._net_show_weights_var = tk.BooleanVar(value=True)
        self._net_hide_isolated_var = tk.BooleanVar(value=False)

        # Scatter plot matrix variables
        self._sp_use_hue_var = tk.BooleanVar(value=False)
        self._sp_hue_col_var = tk.StringVar(value="")
        self._sp_kind_var = tk.StringVar(value="scatter")

        # Column management variables
        self._drop_col_var = tk.StringVar(value="")

        # Status bar text
        self._status_var = tk.StringVar(value="No CSV file loaded.")

        self._build_menu()
        self._build_ui()
        self._bind_shortcuts()
        self._update_controls_state()

    # ------------------------------------------------------------------ UI --

    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        self._file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=self._file_menu)
        self._file_menu.add_command(
            label="Open CSV...", accelerator="Ctrl+O", command=self.load_file
        )
        self._file_menu.add_command(
            label="Reload Original CSV",
            accelerator="Ctrl+R",
            command=self.reload_file,
            state="disabled",
        )
        self._file_menu.add_separator()
        self._file_menu.add_command(
            label="Exit", accelerator="Ctrl+Q", command=self._on_closing
        )

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=10)
        main.pack(fill="both", expand=True)

        # Top toolbar: file controls + CSV options + correlation method
        toolbar = ttk.Frame(main)
        toolbar.pack(fill="x", pady=(0, 8))

        ttk.Button(toolbar, text="Open CSV...", command=self.load_file).pack(
            side="left", padx=(0, 8)
        )
        self._reload_btn = ttk.Button(
            toolbar, text="Reload", command=self.reload_file, state="disabled"
        )
        self._reload_btn.pack(side="left", padx=(0, 14))

        ttk.Label(toolbar, text="Delimiter:").pack(side="left")
        ttk.Combobox(
            toolbar,
            textvariable=self._delimiter_var,
            values=list(DELIMITER_OPTIONS.keys()),
            state="readonly",
            width=12,
        ).pack(side="left", padx=(4, 10))

        ttk.Label(toolbar, text="Decimal:").pack(side="left")
        ttk.Combobox(
            toolbar,
            textvariable=self._decimal_var,
            values=DECIMAL_OPTIONS,
            state="readonly",
            width=4,
        ).pack(side="left", padx=(4, 14))

        ttk.Separator(toolbar, orient="vertical").pack(
            side="left", fill="y", padx=(0, 14)
        )

        ttk.Label(toolbar, text="Correlation method:").pack(side="left")
        ttk.Combobox(
            toolbar,
            textvariable=self._corr_method_var,
            values=CORR_METHODS,
            state="readonly",
            width=10,
        ).pack(side="left", padx=(4, 0))

        # Data preview section (Treeview with vertical & horizontal scrollbars)
        preview_frame = ttk.LabelFrame(
            main, text=f"Data Preview (first {MAX_PREVIEW_ROWS} rows)", padding=6
        )
        preview_frame.pack(fill="both", expand=True, pady=(0, 10))

        tree_container = ttk.Frame(preview_frame)
        tree_container.pack(fill="both", expand=True)

        self._tree = ttk.Treeview(tree_container, show="headings", height=9)
        scroll_y = ttk.Scrollbar(
            tree_container, orient="vertical", command=self._tree.yview
        )
        scroll_x = ttk.Scrollbar(
            tree_container, orient="horizontal", command=self._tree.xview
        )
        self._tree.configure(
            yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set
        )

        self._tree.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")
        tree_container.columnconfigure(0, weight=1)
        tree_container.rowconfigure(0, weight=1)

        # Visualization control panels (3 equal-width columns)
        panels = ttk.Frame(main)
        panels.pack(fill="x", pady=(0, 8))
        panels.columnconfigure(0, weight=1)
        panels.columnconfigure(1, weight=1)
        panels.columnconfigure(2, weight=1)

        self._build_heatmap_panel(panels)
        self._build_network_panel(panels)
        self._build_right_column(panels)

        # Status bar
        status_bar = ttk.Label(
            self.root,
            textvariable=self._status_var,
            relief="sunken",
            anchor="w",
            padding=(8, 3),
        )
        status_bar.pack(side="bottom", fill="x")

    def _build_heatmap_panel(self, parent: ttk.Frame) -> None:
        frame = ttk.LabelFrame(parent, text="Heatmap", padding=10)
        frame.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="Title:").grid(row=0, column=0, sticky="w", pady=3)
        ttk.Entry(frame, textvariable=self._hm_title_var).grid(
            row=0, column=1, sticky="ew", padx=(6, 0), pady=3
        )

        ttk.Label(frame, text="Color palette:").grid(row=1, column=0, sticky="w", pady=3)
        ttk.Combobox(
            frame,
            textvariable=self._hm_cmap_var,
            values=ALL_CMAPS,
            state="readonly",
            width=14,
        ).grid(row=1, column=1, sticky="ew", padx=(6, 0), pady=3)

        ttk.Label(frame, text="Figure size:").grid(row=2, column=0, sticky="w", pady=3)
        ttk.Combobox(
            frame,
            textvariable=self._hm_size_var,
            values=list(FIGURE_SIZES.keys()),
            state="readonly",
            width=14,
        ).grid(row=2, column=1, sticky="ew", padx=(6, 0), pady=3)

        ttk.Label(frame, text="Cell border width:").grid(
            row=3, column=0, sticky="w", pady=3
        )
        ttk.Combobox(
            frame,
            textvariable=self._hm_linewidth_var,
            values=list(LINE_WIDTHS.keys()),
            state="readonly",
            width=14,
        ).grid(row=3, column=1, sticky="ew", padx=(6, 0), pady=3)

        ttk.Checkbutton(
            frame, text="Show data values in cells", variable=self._hm_annot_var
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 2))
        ttk.Checkbutton(
            frame, text="Show colorbar", variable=self._hm_cbar_var
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=2)
        ttk.Checkbutton(
            frame, text="Lock color scale to [-1, 1]", variable=self._hm_lock_scale_var
        ).grid(row=6, column=0, columnspan=2, sticky="w", pady=2)
        ttk.Checkbutton(
            frame, text="Hide upper triangle", variable=self._hm_mask_upper_var
        ).grid(row=7, column=0, columnspan=2, sticky="w", pady=(2, 8))

        self._hm_btn = ttk.Button(
            frame, text="Generate Heatmap", command=self.generate_heatmap
        )
        self._hm_btn.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(4, 0))

    def _build_network_panel(self, parent: ttk.Frame) -> None:
        frame = ttk.LabelFrame(parent, text="Network Diagram", padding=10)
        frame.grid(row=0, column=1, sticky="nsew", padx=6)
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="Node color:").grid(row=0, column=0, sticky="w", pady=3)
        ttk.Combobox(
            frame,
            textvariable=self._net_color_var,
            values=list(NODE_COLORS.keys()),
            state="readonly",
            width=14,
        ).grid(row=0, column=1, sticky="ew", padx=(6, 0), pady=3)

        # Threshold slider with live numeric readout
        self._threshold_label = ttk.Label(frame, text="Threshold |r| > 0.50:")
        self._threshold_label.grid(row=1, column=0, sticky="w", pady=3)
        ttk.Scale(
            frame,
            from_=0.0,
            to=0.99,
            orient="horizontal",
            variable=self._net_threshold_var,
            command=self._on_threshold_change,
        ).grid(row=1, column=1, sticky="ew", padx=(6, 0), pady=3)

        # Node size slider
        self._node_size_label = ttk.Label(frame, text="Node size (1500):")
        self._node_size_label.grid(row=2, column=0, sticky="w", pady=3)
        ttk.Scale(
            frame,
            from_=300,
            to=3000,
            orient="horizontal",
            variable=self._net_node_size_var,
            command=self._on_node_size_change,
        ).grid(row=2, column=1, sticky="ew", padx=(6, 0), pady=3)

        # Font size slider
        self._font_size_label = ttk.Label(frame, text="Font size (10):")
        self._font_size_label.grid(row=3, column=0, sticky="w", pady=3)
        ttk.Scale(
            frame,
            from_=6,
            to=24,
            orient="horizontal",
            variable=self._net_font_size_var,
            command=self._on_font_size_change,
        ).grid(row=3, column=1, sticky="ew", padx=(6, 0), pady=3)

        # Layout seed for reproducible spring layout
        ttk.Label(frame, text="Layout seed:").grid(row=4, column=0, sticky="w", pady=3)
        ttk.Spinbox(
            frame, from_=0, to=99999, textvariable=self._net_seed_var, width=10
        ).grid(row=4, column=1, sticky="w", padx=(6, 0), pady=3)

        ttk.Checkbutton(
            frame, text="Show node labels", variable=self._net_show_labels_var
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=(6, 2))
        ttk.Checkbutton(
            frame, text="Show edge weights", variable=self._net_show_weights_var
        ).grid(row=6, column=0, columnspan=2, sticky="w", pady=2)
        ttk.Checkbutton(
            frame,
            text="Hide isolated nodes",
            variable=self._net_hide_isolated_var,
        ).grid(row=7, column=0, columnspan=2, sticky="w", pady=(2, 8))

        self._net_btn = ttk.Button(
            frame,
            text="Generate Network Diagram",
            command=self.generate_network,
        )
        self._net_btn.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(4, 0))

    def _build_right_column(self, parent: ttk.Frame) -> None:
        right = ttk.Frame(parent)
        right.grid(row=0, column=2, sticky="nsew", padx=(6, 0))
        right.columnconfigure(0, weight=1)

        # Scatter plot matrix section
        sp_frame = ttk.LabelFrame(right, text="Scatter Plot Matrix", padding=10)
        sp_frame.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
        sp_frame.columnconfigure(1, weight=1)

        ttk.Checkbutton(
            sp_frame,
            text="Color points by variable (hue)",
            variable=self._sp_use_hue_var,
            command=self._update_hue_state,
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))

        self._hue_label = ttk.Label(sp_frame, text="Hue column:", state="disabled")
        self._hue_label.grid(row=1, column=0, sticky="w", pady=3)
        self._hue_combo = ttk.Combobox(
            sp_frame,
            textvariable=self._sp_hue_col_var,
            state="disabled",
            width=16,
        )
        self._hue_combo.grid(row=1, column=1, sticky="ew", padx=(6, 0), pady=3)

        ttk.Label(sp_frame, text="Plot kind:").grid(row=2, column=0, sticky="w", pady=3)
        ttk.Combobox(
            sp_frame,
            textvariable=self._sp_kind_var,
            values=PAIRPLOT_KINDS,
            state="readonly",
            width=16,
        ).grid(row=2, column=1, sticky="ew", padx=(6, 0), pady=3)

        self._sp_btn = ttk.Button(
            sp_frame,
            text="Generate Scatter Plot Matrix",
            command=self.generate_scatterplot,
        )
        self._sp_btn.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(10, 0))

        # Column management section
        col_frame = ttk.LabelFrame(right, text="Column Management", padding=10)
        col_frame.grid(row=1, column=0, sticky="nsew")
        col_frame.columnconfigure(0, weight=1)

        ttk.Label(col_frame, text="Select column to drop:").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 4)
        )
        self._drop_combo = ttk.Combobox(
            col_frame,
            textvariable=self._drop_col_var,
            state="disabled",
        )
        self._drop_combo.grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=(0, 8))

        self._drop_btn = ttk.Button(
            col_frame, text="Drop", width=8, command=self.drop_column
        )
        self._drop_btn.grid(row=1, column=1, sticky="e", pady=(0, 8))

        self._restore_btn = ttk.Button(
            col_frame,
            text="Restore All Dropped Columns",
            command=self.restore_columns,
        )
        self._restore_btn.grid(row=2, column=0, columnspan=2, sticky="ew")

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-o>", lambda _e: self.load_file())
        self.root.bind("<Control-r>", lambda _e: self.reload_file())
        self.root.bind("<Control-q>", lambda _e: self._on_closing())
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)

    # ---------------------------------------------------- Slider callbacks --

    def _on_threshold_change(self, value: str) -> None:
        val = round(float(value), 2)
        self._net_threshold_var.set(val)
        self._threshold_label.config(text=f"Threshold |r| > {val:.2f}:")

    def _on_node_size_change(self, value: str) -> None:
        val = int(round(float(value) / 50.0) * 50)
        self._net_node_size_var.set(val)
        self._node_size_label.config(text=f"Node size ({val}):")

    def _on_font_size_change(self, value: str) -> None:
        val = int(round(float(value)))
        self._net_font_size_var.set(val)
        self._font_size_label.config(text=f"Font size ({val}):")

    # ------------------------------------------------------- State updates --

    def _update_hue_state(self) -> None:
        has_cols = self._df is not None and len(self._df.columns) > 0
        if self._sp_use_hue_var.get() and has_cols:
            self._hue_label.config(state="normal")
            self._hue_combo.config(state="readonly")
        else:
            self._hue_label.config(state="disabled")
            self._hue_combo.config(state="disabled")

    def _update_controls_state(self) -> None:
        has_file = self._raw_df is not None
        has_cols = self._df is not None and len(self._df.columns) > 0
        has_dropped = (
            self._raw_df is not None
            and self._df is not None
            and len(self._df.columns) < len(self._raw_df.columns)
        )

        self._file_menu.entryconfig(
            "Reload Original CSV", state="normal" if has_file else "disabled"
        )
        self._reload_btn.config(state="normal" if has_file else "disabled")

        plot_state = "normal" if has_cols else "disabled"
        self._hm_btn.config(state=plot_state)
        self._net_btn.config(state=plot_state)
        self._sp_btn.config(state=plot_state)

        self._drop_combo.config(state="readonly" if has_cols else "disabled")
        self._drop_btn.config(state="normal" if has_cols else "disabled")
        self._restore_btn.config(state="normal" if has_dropped else "disabled")
        self._update_hue_state()

    def _refresh_column_widgets(self) -> None:
        col_names = list(self._df.columns) if self._df is not None else []
        self._hue_combo["values"] = col_names
        self._drop_combo["values"] = col_names

        if col_names:
            if self._sp_hue_col_var.get() not in col_names:
                self._sp_hue_col_var.set(col_names[0])
            if self._drop_col_var.get() not in col_names:
                self._drop_col_var.set(col_names[0])
        else:
            self._sp_hue_col_var.set("")
            self._drop_col_var.set("")

    def _refresh_preview(self) -> None:
        self._tree.delete(*self._tree.get_children())
        if self._df is None or self._df.empty and len(self._df.columns) == 0:
            self._tree["columns"] = ()
            return

        col_names = [str(c) for c in self._df.columns]
        # Use stable internal column IDs to handle duplicate or unusual names safely
        col_ids = [f"col_{i}" for i in range(len(col_names))]
        self._tree["columns"] = col_ids

        for col_id, name in zip(col_ids, col_names):
            self._tree.heading(col_id, text=name)
            col_width = max(90, min(220, len(name) * 9 + 24))
            self._tree.column(col_id, width=col_width, minwidth=70, stretch=False)

        preview_df = self._df.head(MAX_PREVIEW_ROWS)
        for row_tuple in preview_df.itertuples(index=False, name=None):
            formatted: list[str] = []
            for val in row_tuple:
                if pd.isna(val):
                    text = ""
                else:
                    text = str(val)
                    if len(text) > MAX_CELL_CHARS:
                        text = text[: MAX_CELL_CHARS - 1] + "…"
                formatted.append(text)
            self._tree.insert("", "end", values=formatted)

    def _update_status(self, extra: str | None = None) -> None:
        if self._df is None or self._filepath is None:
            self._status_var.set(extra or "No CSV file loaded.")
            self.root.title(APP_TITLE)
            return

        rows, cols = self._df.shape
        num_cols = self._df.select_dtypes(include="number").shape[1]
        sep_display = "\\t" if self._used_delimiter == "\t" else self._used_delimiter
        summary = (
            f"{self._filepath.name} | {rows} rows × {cols} cols "
            f"({num_cols} numeric) | sep='{sep_display}' | {self._used_encoding}"
        )
        if extra:
            summary = f"{summary} | {extra}"
        self._status_var.set(summary)
        self.root.title(f"{self._filepath.name} — {APP_TITLE}")

    # -------------------------------------------------------- File actions --

    def load_file(self) -> None:
        filepath = filedialog.askopenfilename(
            title="Open CSV File",
            filetypes=(("CSV files", "*.csv"), ("All files", "*.*")),
            parent=self.root,
        )
        if not filepath:
            return
        self._load_path(Path(filepath))

    def reload_file(self) -> None:
        if self._filepath is None:
            return
        if not self._filepath.exists():
            messagebox.showerror(
                "File Not Found",
                f"The file no longer exists:\n{self._filepath}",
                parent=self.root,
            )
            return
        self._load_path(self._filepath)

    def _load_path(self, path: Path) -> None:
        delimiter = DELIMITER_OPTIONS.get(self._delimiter_var.get())
        decimal = self._decimal_var.get()

        try:
            df, encoding, used_sep = read_csv_smart(
                path, delimiter=delimiter, decimal=decimal
            )
        except Exception as exc:
            messagebox.showerror(
                "Load Error", f"Failed to load CSV file:\n{exc}", parent=self.root
            )
            return

        if len(df.columns) == 0:
            messagebox.showwarning(
                "Empty File",
                "The selected CSV file contains no columns.",
                parent=self.root,
            )
            return

        self._filepath = path
        self._raw_df = df.copy()
        self._df = df.copy()
        self._used_encoding = encoding
        self._used_delimiter = used_sep

        self._refresh_column_widgets()
        self._refresh_preview()
        self._update_controls_state()
        self._update_status("Loaded successfully")

    # --------------------------------------------------- Column management --

    def drop_column(self) -> None:
        if self._df is None or len(self._df.columns) == 0:
            messagebox.showinfo(
                "No Data", "Please load a CSV file first.", parent=self.root
            )
            return

        col_name = self._drop_col_var.get()
        if not col_name or col_name not in self._df.columns:
            messagebox.showwarning(
                "No Column Selected", "Please select a column to drop.", parent=self.root
            )
            return

        self._df = self._df.drop(columns=[col_name])
        self._refresh_column_widgets()
        self._refresh_preview()
        self._update_controls_state()
        self._update_status(f"Dropped column '{col_name}'")

    def restore_columns(self) -> None:
        if self._raw_df is None:
            return
        self._df = self._raw_df.copy()
        self._refresh_column_widgets()
        self._refresh_preview()
        self._update_controls_state()
        self._update_status("Restored all original columns")

    # ------------------------------------------------------ Visualizations --

    def generate_heatmap(self) -> None:
        if self._df is None:
            messagebox.showinfo(
                "No Data", "Please load a CSV file first.", parent=self.root
            )
            return

        method = self._corr_method_var.get()
        try:
            corr = compute_correlation(self._df, method=method)
            title = self._hm_title_var.get().strip() or (
                f"Correlation Matrix Heatmap ({method.capitalize()})"
            )
            cmap = self._hm_cmap_var.get()
            figsize = FIGURE_SIZES.get(self._hm_size_var.get(), (8, 6))
            linewidth = LINE_WIDTHS.get(self._hm_linewidth_var.get(), 0.5)

            mask = (
                np.triu(np.ones_like(corr, dtype=bool), k=1)
                if self._hm_mask_upper_var.get()
                else None
            )

            heatmap_kwargs: dict[str, Any] = {
                "annot": self._hm_annot_var.get(),
                "cmap": cmap,
                "fmt": ".2f",
                "linewidths": linewidth,
                "cbar": self._hm_cbar_var.get(),
                "mask": mask,
            }
            if self._hm_lock_scale_var.get():
                heatmap_kwargs["vmin"] = -1.0
                heatmap_kwargs["vmax"] = 1.0
                if cmap in DIVERGING_CMAPS:
                    heatmap_kwargs["center"] = 0.0

            fig, ax = plt.subplots(figsize=figsize)
            sns.heatmap(corr, ax=ax, **heatmap_kwargs)
            ax.set_title(title)
            plt.xticks(rotation=45, ha="right")
            plt.yticks(rotation=0)
            fig.tight_layout()
            plt.show()
        except Exception as exc:
            messagebox.showerror(
                "Heatmap Error",
                f"Failed to generate heatmap:\n{exc}",
                parent=self.root,
            )

    def generate_network(self) -> None:
        if self._df is None:
            messagebox.showinfo(
                "No Data", "Please load a CSV file first.", parent=self.root
            )
            return

        method = self._corr_method_var.get()
        threshold = float(self._net_threshold_var.get())
        try:
            seed = int(self._net_seed_var.get())
        except (ValueError, tk.TclError):
            seed = 42

        try:
            corr = compute_correlation(self._df, method=method)
            graph = nx.Graph()
            graph.add_nodes_from(corr.columns)

            cols = list(corr.columns)
            for i in range(len(cols)):
                for j in range(i + 1, len(cols)):
                    weight = corr.iloc[i, j]
                    if pd.notna(weight) and abs(weight) > threshold:
                        graph.add_edge(cols[i], cols[j], weight=float(weight))

            if self._net_hide_isolated_var.get():
                isolated = list(nx.isolates(graph))
                graph.remove_nodes_from(isolated)
                if graph.number_of_nodes() == 0:
                    messagebox.showinfo(
                        "No Connections",
                        f"No correlations exceeded |r| > {threshold:.2f}.\n"
                        "Lower the threshold or uncheck 'Hide isolated nodes'.",
                        parent=self.root,
                    )
                    return

            fig, ax = plt.subplots(figsize=(9, 7))
            pos = nx.spring_layout(graph, seed=seed)

            node_color = NODE_COLORS.get(self._net_color_var.get(), "skyblue")
            edges = list(graph.edges(data=True))
            edge_colors = [
                "#1f77b4" if data["weight"] >= 0 else "#d62728"
                for _, _, data in edges
            ]
            edge_widths = [1.0 + 3.0 * abs(data["weight"]) for _, _, data in edges]

            nx.draw_networkx_nodes(
                graph,
                pos,
                ax=ax,
                node_size=int(self._net_node_size_var.get()),
                node_color=node_color,
                edgecolors="#333333",
                linewidths=1.0,
            )
            if edges:
                nx.draw_networkx_edges(
                    graph,
                    pos,
                    ax=ax,
                    edge_color=edge_colors,
                    width=edge_widths,
                    alpha=0.85,
                )

            if self._net_show_labels_var.get():
                nx.draw_networkx_labels(
                    graph,
                    pos,
                    ax=ax,
                    font_size=int(self._net_font_size_var.get()),
                    font_color="black",
                )

            if self._net_show_weights_var.get() and edges:
                edge_labels = {
                    (u, v): f"{data['weight']:.2f}" for u, v, data in edges
                }
                nx.draw_networkx_edge_labels(
                    graph,
                    pos,
                    edge_labels=edge_labels,
                    ax=ax,
                    font_size=max(7, int(self._net_font_size_var.get()) - 2),
                )

            legend_handles = [
                Line2D([0], [0], color="#1f77b4", lw=2.5, label="Positive correlation"),
                Line2D([0], [0], color="#d62728", lw=2.5, label="Negative correlation"),
            ]
            ax.legend(handles=legend_handles, loc="upper right", frameon=True)
            ax.set_title(
                f"Correlation Network ({method.capitalize()}, |r| > {threshold:.2f})"
            )
            ax.axis("off")
            fig.tight_layout()
            plt.show()
        except Exception as exc:
            messagebox.showerror(
                "Network Diagram Error",
                f"Failed to generate network diagram:\n{exc}",
                parent=self.root,
            )

    def generate_scatterplot(self) -> None:
        if self._df is None:
            messagebox.showinfo(
                "No Data", "Please load a CSV file first.", parent=self.root
            )
            return

        use_hue = self._sp_use_hue_var.get()
        hue_col = self._sp_hue_col_var.get() if use_hue else None
        kind = self._sp_kind_var.get()

        numeric_cols = list(self._df.select_dtypes(include="number").columns)
        plot_vars = [c for c in numeric_cols if c != hue_col]

        if len(plot_vars) < 2:
            messagebox.showerror(
                "Insufficient Numeric Columns",
                "At least 2 numeric columns (excluding the hue column) are required "
                "to generate a scatter plot matrix.",
                parent=self.root,
            )
            return

        if len(plot_vars) > PAIRPLOT_WARN_THRESHOLD:
            proceed = messagebox.askyesno(
                "Large Matrix Warning",
                f"The scatter plot matrix will draw {len(plot_vars)}×{len(plot_vars)} "
                f"subplots ({len(plot_vars) ** 2} panels), which may be slow.\n\n"
                "Consider dropping extra columns first. Continue anyway?",
                parent=self.root,
            )
            if not proceed:
                return

        try:
            self.root.config(cursor="watch")
            self.root.update_idletasks()

            kwargs: dict[str, Any] = {
                "vars": plot_vars,
                "kind": kind,
            }
            if hue_col:
                kwargs["hue"] = hue_col

            grid = sns.pairplot(self._df, **kwargs)
            title = (
                f"Scatter Plot Matrix ({kind}, hue={hue_col})"
                if hue_col
                else f"Scatter Plot Matrix ({kind})"
            )
            grid.figure.suptitle(title, y=1.02)
            plt.show()
        except Exception as exc:
            messagebox.showerror(
                "Scatter Plot Error",
                f"Failed to generate scatter plot matrix:\n{exc}",
                parent=self.root,
            )
        finally:
            self.root.config(cursor="")

    def _on_closing(self) -> None:
        plt.close("all")
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    CorrelationMatrixVisualizerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
