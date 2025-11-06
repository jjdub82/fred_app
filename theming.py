# theming.py
import matplotlib

# Thermo Fisher–style palette
TFS_RED   = "#DA291C"   # primary - area line/accents
TFS_BLUE  = "#005B94"   # secondary - US line
TFS_CHAR  = "#2F2F2F"   # axis/labels
TFS_SILV  = "#B5B5B5"   # light grid

# Expose these so ui.py can import them
AREA_COLOR = TFS_RED
US_COLOR   = TFS_BLUE

def apply_matplotlib_defaults():
    """Apply lightweight, Thermo Fisher–style defaults for Matplotlib."""
    matplotlib.rcParams.update({
        "axes.titlesize": 10,
        "axes.labelsize": 9,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "axes.edgecolor": TFS_CHAR,
        "text.color": TFS_CHAR,
        "axes.labelcolor": TFS_CHAR,
        "xtick.color": TFS_CHAR,
        "ytick.color": TFS_CHAR,
        "grid.color": TFS_SILV,
        "grid.alpha": 0.25,
        "figure.autolayout": False,
    })
