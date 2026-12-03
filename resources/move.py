"""
P.R.P moving and relocation module with robust permission-error trapping.
"""
from enum import Enum
import pandas as pd

import text
from directory import TARGET_DIRECTORY


class _SecondChoiceMove(Enum):
    """
    Defines allowable inputs for move menu options.
    """
    FILE = "file"
    ENTRY = "entry"
    ALL = "all"


def _move():
    """
    Runs the move menu and functionality.
    """
    text.second_choice_move_options()
    print(" ")
    second_choice = input("What would you like to move? ").strip().lower()

    try:
        second_choice = _SecondChoiceMove(second_choice)

        if second_choice == _SecondChoiceMove.FILE:
            print(" ")
            print("You have chosen to MOVE a TYPE file to another GROUP folder.")
            _move_type_file()

        elif second_choice == _SecondChoiceMove.ENTRY:
            print(" ")
            print("You have chosen to MOVE an ENTRY to another TYPE file.")
            _move_single_entry()

        elif second_choice == _SecondChoiceMove.ALL:
            print(" ")
            print("You have chosen to MERGE ALL entries to another TYPE file.")
            _move_all_entries()

    except ValueError:
        valid_options = ", ".join([c.value for c in _SecondChoiceMove])
        print(f"Error: Invalid Choice. Please choose from: {valid_options}")


def _re_sort_file(file_path):
    """
    Recalculates scores and re-sorts a CSV file by overall score descending.
    """
    weights = {
        "Availability": 0.50 / 6, "Expense": 0.50 / 6, "Activity": 0.50 / 6,
        "Coolness": 0.50 / 6, "Corey": 0.50 / 6, "Kathryn": 0.50 / 6,
        "Environmental Control": 0.35 / 8, "Time Commitment": 0.35 / 8, "Hardiness": 0.35 / 8,
        "Handling": 0.35 / 8, "Bonding": 0.35 / 8, "Danger": 0.35 / 8,
        "Destructiveness": 0.35 / 8, "Odor": 0.35 / 8,
        "Required Space": 0.15 / 6, "Dietary Complexity": 0.15 / 6, "Vet Availability": 0.15 / 6,
        "Intelligence": 0.15 / 6, "Noise": 0.15 / 6, "Cleanliness": 0.15 / 6
    }
    try:
        df = pd.read_csv(file_path)
        for i in df.index:
            total_score = 0.0
            for score_col, weight in weights.items():
                try:
                    val = float(df.at[i, score_col])
                except (ValueError, KeyError):
                    val = 0.0
                total_score += val * weight
            df.at[i, "Overall Score"] = round(total_score, 4)
        
        df = df.sort_values(by="Overall Score", ascending=False)
        df.to_csv(file_path, index=False)
    except PermissionError:
        print(f"Warning: Could not automatically re-sort {file_path.name} because it is currently write-locked.")
    except Exception as e:
        print(f"Warning: Failed to automatically re-sort {file_path}. {e}")


def _move_type_file():
    """
    Moves a type file from one group folder to another.
    """
    source_group = input("Which group folder is the type file currently in? ").strip().lower()
    source_group_path = TARGET_DIRECTORY / source_group
    if not source_group_path.exists() or not source_group_path.is_dir():
        print(f"ERROR: Source group folder '{source_group}' does not exist.")
        return

    target_file = input("Enter the name of the type file to move: ").strip().lower()
    if not target_file:
        print("ERROR: File name cannot be empty.")
        return
    if not target_file.endswith(".csv"):
        target_file += ".csv"

    source_file_path = source_group_path / target_file
    if not source_file_path.exists() or not source_file_path.is_file():
        print(f"ERROR: The file '{target_file}' does not exist in '{source_group}'.")
        return

    dest_group = input("Which group folder should this file move into? ").strip().lower()
    dest_group_path = TARGET_DIRECTORY / dest_group
    if not dest_group_path.exists() or not dest_group_path.is_dir():
        print(f"ERROR: Destination group folder '{dest_group}' does not exist.")
        return

    dest_file_path = dest_group_path / target_file
    if dest_file_path.exists():
        print(f"ERROR: A file named '{target_file}' already exists in '{dest_group}'.")
        return

    print(" ")
    confirm = input(f"Are you sure you want to move '{target_file}' from '{source_group}' to '{dest_group}'? (yes/no): ").strip().lower()
    if confirm != "yes":
        print("Move canceled.")
        return

    try:
        source_file_path.rename(dest_file_path)
        print(f"\nSuccess! Successfully moved file to: {dest_file_path}")
    except PermissionError:
        print(f"\nCRITICAL ERROR: File relocation failed! The file '{target_file}' is open in another app and cannot be renamed.")
    except OSError as e:
        print(f"Error: Could not move file. {e}")

def _move_single_entry():
    """
    Moves a single entry from one type file to another, then re-sorts the destination.
    """
    source_group = input("Source group folder: ").strip().lower()
    source_file = input("Source type file name: ").strip().lower()
    if not source_file.endswith(".csv"):
        source_file += ".csv"
    
    source_path = TARGET_DIRECTORY / source_group / source_file
    if not source_path.exists():
        print("ERROR: Source file location does not exist.")
        return

    entry_name = input("Enter the 'Name' of the entry to move: ").strip().lower()

    dest_group = input("Destination group folder: ").strip().lower()
    dest_file = input("Destination type file name: ").strip().lower()
    if not dest_file.endswith(".csv"):
        dest_file += ".csv"

    dest_path = TARGET_DIRECTORY / dest_group / dest_file
    if not dest_path.exists():
        print("ERROR: Destination file location does not exist.")
        return

    try:
        df_src = pd.read_csv(source_path)
        df_dest = pd.read_csv(dest_path)
    except Exception as e:
        print(f"ERROR: Could not read CSV files. {e}")
        return

    df_src['Name'] = df_src['Name'].astype(str).str.strip().str.lower()
    match_mask = df_src['Name'] == entry_name

    if not match_mask.any():
        print(f"ERROR: Entry '{entry_name}' not found in source file.")
        return

    print(" ")
    confirm = input(f"Are you sure you want to move entry '{entry_name}' to '{dest_file}'? (yes/no): ").strip().lower()
    if confirm != "yes":
        print("Move canceled.")
        return

    row_to_move = df_src[match_mask]
    df_src = df_src[~match_mask]
    df_dest = pd.concat([df_dest, row_to_move], ignore_index=True)

    try:
        # Test saving source first
        df_src.to_csv(source_path, index=False)
    except PermissionError:
        print(f"\nCRITICAL ERROR: Transaction aborted! The source file '{source_file}' is locked by Excel.")
        return

    try:
        df_dest.to_csv(dest_path, index=False)
        _re_sort_file(dest_path)
        print(f"\nSuccess! Entry moved to {dest_file} and destination re-sorted.")
    except PermissionError:
        print(f"\nCRITICAL ERROR: Destination locked! Entry was removed from source but couldn't be saved into '{dest_file}' because it is open in Excel.")
    except Exception as e:
        print(f"Error: Could not finalize entry relocation. {e}")


def _move_all_entries():
    """
    Moves all entries from one type file to another, re-sorts destination, and deletes old file.
    """
    source_group = input("Source group folder: ").strip().lower()
    source_file = input("Source type file to drain: ").strip().lower()
    if not source_file.endswith(".csv"):
        source_file += ".csv"
    
    source_path = TARGET_DIRECTORY / source_group / source_file
    if not source_path.exists():
        print("ERROR: Source file does not exist.")
        return

    dest_group = input("Destination group folder: ").strip().lower()
    dest_file = input("Destination type file to merge into: ").strip().lower()
    if not dest_file.endswith(".csv"):
        dest_file += ".csv"

    dest_path = TARGET_DIRECTORY / dest_group / dest_file
    if not dest_path.exists():
        print("ERROR: Destination file does not exist.")
        return

    if source_path == dest_path:
        print("ERROR: Source and destination files cannot be the same file.")
        return

    print(" ")
    confirm = input(f"WARNING: This will migrate ALL entries from '{source_file}' into '{dest_file}' and PERMANENTLY delete '{source_file}'. Proceed? (yes/no): ").strip().lower()
    if confirm != "yes":
        print("Merge operation canceled.")
        return

    try:
        df_src = pd.read_csv(source_path)
        df_dest = pd.read_csv(dest_path)
    except Exception as e:
        print(f"ERROR: Could not load data files. {e}")
        return

    df_combined = pd.concat([df_dest, df_src], ignore_index=True)

    try:
        df_combined.to_csv(dest_path, index=False)
        _re_sort_file(dest_path)
    except PermissionError:
        print(f"\nCRITICAL ERROR: Merge failed! The destination spreadsheet '{dest_file}' is open in Excel.")
        return

    try:
        source_path.unlink()
        print(f"\nSuccess! All entries migrated to {dest_file}, target re-sorted, and '{source_file}' deleted.")
    except PermissionError:
        print(f"\nWarning: Entries were merged successfully into '{dest_file}', but the empty source file '{source_file}' could not be deleted because it is currently locked.")
    except Exception as e:
        print(f"Error: Execution failure during merge cleanup. {e}")
