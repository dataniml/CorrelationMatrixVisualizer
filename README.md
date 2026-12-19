# Correlation Matrix Visualizer v2.0

Correlation Matrix Visualizer is a desktop GUI tool built with Python and Tkinter for inspecting CSV datasets and generating three types of correlation visualizations: **heatmaps**, **network diagrams**, and **scatter plot matrices**. Version 2.0 replaces the prototype script from v1.0 with a class-based design, scrollable data preview, smart CSV import options, fixed correlation calculations, and more flexible plotting controls.

## Features

### Smart CSV Loading & Data Preview
* **Delimiter & decimal options:** Choose `Auto` delimiter detection (sniffs the first 8,192 characters for `,`, `;`, `\t`, or `|`, defaulting to `,`) or explicitly select `Comma (,)`, `Semicolon (;)`, `Tab (\t)`, or `Pipe (|)`. Supports both `.` and `,` decimal separators.
* **Encoding fallback:** Attempts to decode files sequentially using `utf-8-sig`, `utf-8`, `cp1252`, and `latin-1`.
* **Scrollable table preview:** Displays the first 100 rows in a `ttk.Treeview` with vertical and horizontal scrollbars (long cell values are truncated to 48 characters in the preview without affecting the underlying data).
* **Status bar summary:** Shows filename, row and column counts, number of numeric columns, detected delimiter, and encoding.
* **Column management:** Drop individual columns before plotting, restore all dropped columns at any time (`Restore All Dropped Columns`), or reload the original CSV from disk (`Reload` / `Ctrl+R`).

### Correlation Computation
* Supports **`pearson`**, **`spearman`**, and **`kendall`** correlation methods.
* Filters strictly to numeric columns (`numeric_only=True`) and checks that at least 2 numeric columns remain before plotting.

### Heatmap
* Custom plot title (defaults to `Correlation Matrix Heatmap (<Method>)`).
* **Color palettes:**
  * Diverging: `coolwarm`, `vlag`, `RdBu_r`, `Spectral`, `BrBG`
  * Sequential: `viridis`, `Blues`, `Greens`, `Oranges`, `Reds`, `Purples`
* **Figure sizes:** `Small (6x4)`, `Normal (8x6)`, `Large (10x8)`, `Extra Large (12x10)`.
* **Cell border widths:** `None (0.0)`, `Thin (0.2)`, `Normal (0.5)`, `Wide (1.0)`, `Widest (1.5)`.
* Toggles for cell value annotations (`.2f`), colorbar visibility, locking the color scale to `[-1, 1]` (with `center=0.0` for diverging palettes), and masking the upper triangle.
* Rotated axis labels (`45°`) and automatic `tight_layout()` adjustment.

### Network Diagram
* Built with `NetworkX` in a dedicated Matplotlib figure for each render.
* Adjustable correlation threshold slider (`|r| > 0.00` to `0.99`, default `0.50`).
* Controls for node color (`Skyblue`, `Steelblue`, `Green`, `Orange`, `Red`, `Purple`, `Gold`), node size (`300–3000`, default `1500`), label font size (`6–24`, default `10`), and a reproducible `spring_layout` seed (`0–99999`, default `42`).
* Signed edge styling with legend: blue (`#1f77b4`) for positive correlations and red (`#d62728`) for negative correlations, with line width scaled by `|r|`.
* Toggles for node labels, `.2f`-formatted edge weights, and hiding isolated nodes.

### Scatter Plot Matrix
* Built on Seaborn's `pairplot` with selectable plot kinds: `scatter`, `kde`, `reg`, and `hist`.
* Optional grouping/coloring by any column (`hue`).
* Automatically limits plotted axes to numeric columns (excluding the selected `hue` column) and warns before rendering matrices larger than 10×10 subplots.

## How to Use

1. Run `CorrelationMatrixVisualizer_v2.py`.
2. Select a delimiter (default: `Auto`) and decimal separator (default: `.`) in the top toolbar if needed.
3. Click **`Open CSV...`** (`Ctrl+O`) to load a CSV file. If you adjust delimiter or decimal settings afterward, click **`Reload`** (`Ctrl+R`) to re-read the file with the updated settings.
4. Inspect the data in the preview table. Use **`Column Management`** to drop unwanted columns (for example, IDs or noisy features) and **`Restore All Dropped Columns`** if you want them back.
5. Select the correlation method (`pearson`, `spearman`, or `kendall`).
6. Configure the desired options in the **`Heatmap`**, **`Network Diagram`**, or **`Scatter Plot Matrix`** panel and click the corresponding **`Generate`** button. Figures open in interactive Matplotlib windows, where you can zoom, pan, or save images via the toolbar.

## Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| `Ctrl+O` | Open CSV file |
| `Ctrl+R` | Reload original CSV file |
| `Ctrl+Q` | Close all plots and exit |

## Changes from v1.0

* Refactored global and single-letter state variables into a structured `CorrelationMatrixVisualizerApp` class.
* Replaced the stacked `Canvas`/`Label` preview grid with a scrollable `ttk.Treeview` (fixes misaligned column headers, stacked widgets on reload, and lingering hidden labels).
* Fixed `Drop` button crashes before loading a file (`NameError`) and when dropping the last remaining column (`TclError`), and added a restore button.
* Added `numeric_only=True` filtering so mixed-type CSV files work with current versions of `pandas`, and removed an unused `corr()` call that broke scatter plot matrices when using a categorical `hue` column.
* Fixed the reversed cell border width order in heatmap settings (`Normal`/`Wider`/`Widest` previously mapped to `0.5`/`0.2`/`0.8`).
* Locked the heatmap color scale to `[-1, 1]` by default (centered at `0.0` for diverging palettes) and added upper-triangle masking, rotated labels, and `tight_layout()`.
* Upgraded network diagrams with a threshold slider, reproducible layout seed, `.2f` edge weight labels, signed edge colors and widths with legend, isolated-node filtering, and isolated `plt.subplots()` figures.
* Removed the legacy block on `kde` with `hue`, added `hist` plot kind, and added a warning prompt before generating large pairplots.
* Added `spearman` and `kendall` correlation methods, smart CSV delimiter/encoding handling, decimal selection, keyboard shortcuts, and GUI startup checks for missing libraries.
* Replaced the leaked `tempfile.mkstemp()` icon and Windows-only `iconbitmap()` call with an in-memory transparent `PhotoImage`.

## Notes & Limitations

* **Preview vs. computation:** Only the first 100 rows are shown in the GUI preview, and cells longer than 48 characters are truncated for display. All visualizations still compute from the full dataset (minus any dropped columns).
* **Constant columns:** Numeric columns with zero variance produce `NaN` entries in the correlation matrix. If every correlation evaluates to `NaN`, the program displays an error message.
* **Exporting plots:** Save charts using Matplotlib's built-in figure window toolbar (there is no separate export menu in the main GUI).

## Requirements & Installation

* **Python 3.10+** (includes `tkinter` on standard Windows installs)
* **`pandas`**
* **`numpy`**
* **`matplotlib`**
* **`seaborn`**
* **`networkx`**

Standard library modules used: `csv`, `pathlib`, `tkinter`, and `typing`.

Install required packages:

```bash
pip install pandas numpy matplotlib seaborn networkx
```

Run the application:

```bash
python CorrelationMatrixVisualizer_v2.py
```

*(On Windows, you can rename the file extension to `.pyw` if you prefer launching it without a console window.)*

**© Data Animal 2025**
