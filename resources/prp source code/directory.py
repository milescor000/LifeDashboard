"""
P.R.P directory management module with dynamic executable path resolution.
"""
import sys
from pathlib import Path

# Detect if the program is frozen inside a standalone PyInstaller executable package
if getattr(sys, "frozen", False):
    # Targets the literal directory where your compiled .exe file physically sits
    EXECUTION_DIRECTORY = Path(sys.executable).resolve().parent
else:
    # Falls back to standard script location rules for seamless VS Code terminal execution
    SCRIPT_DIRECTORY = Path(__file__).resolve().parent
    EXECUTION_DIRECTORY = SCRIPT_DIRECTORY.parent

# Standardize the database folder location across both runtimes
TARGET_DIRECTORY = EXECUTION_DIRECTORY / "animals"

# Ensure the database system tree directory folder exists layout-wide
TARGET_DIRECTORY.mkdir(parents=True, exist_ok=True)
