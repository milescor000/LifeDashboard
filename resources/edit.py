"""
P.R.P editing module with robust string normalization, bounds validation, and spreadsheet lock guards.
"""
from enum import Enum
import pandas as pd

import text
from directory import TARGET_DIRECTORY


class _SecondChoiceEdit(Enum):
    """
    Defines allowable inputs for edit menu options.
    """
    GROUP = "group"
    TYPE = "type"
    ENTRY = "entry"


def _edit():
    """
    Runs the edit menu and functionality.
    """
    text.second_choice_edit_options()
    print(" ")
    second_choice = input("What would you like to edit? ").strip().lower()

    try:
        second_choice = _SecondChoiceEdit(second_choice)

        if second_choice == _SecondChoiceEdit.GROUP:
            print(" ")
            print("You have chosen to EDIT a GROUP folder name.")
            _edit_group()

        elif second_choice == _SecondChoiceEdit.TYPE:
            print(" ")
            print("You have chosen to EDIT a TYPE file name.")
            _edit_type()

        elif second_choice == _SecondChoiceEdit.ENTRY:
            print(" ")
            print("You have chosen to EDIT an ENTRY.")
            _edit_entry()

    except ValueError:
        valid_options = ", ".join([c.value for c in _SecondChoiceEdit])
        print(f"Error: Invalid Choice. Please choose from: {valid_options}")


def _get_validated_edit_score(prompt_text, current_val):
    """
    Validation loop for metric modifications. Allows blank strings to keep the current value, 
    but forces any entered replacement to be numeric bounds from 1.0 to 5.0.
    """
    while True:
        val = input(prompt_text).strip()
        if val == "":
            return val  # Signals to keep current property value unmodified
        try:
            score = float(val)
            if 1.0 <= score <= 5.0:
                return str(score)
            print("ERROR: Score must be a number between 1 and 5.")
        except ValueError:
            print("ERROR: Invalid selection. Please enter a valid number or leave blank.")


def _edit_group():
    """
    Renames an existing group folder.
    """
    old_group_name = input("Enter the name of the group folder to rename: ").strip().lower()
    if not old_group_name:
        print("ERROR: Folder name cannot be empty.")
        return

    old_group_path = TARGET_DIRECTORY / old_group_name
    if not old_group_path.exists() or not old_group_path.is_dir():
        print(f"ERROR: The group folder '{old_group_name}' does not exist.")
        return

    new_group_name = input("Enter the NEW name for this group folder: ").strip().lower()
    if not new_group_name:
        print("ERROR: New folder name cannot be empty.")
        return

    new_group_path = TARGET_DIRECTORY / new_group_name
    if new_group_path.exists():
        print(f"ERROR: A folder or file named '{new_group_name}' already exists.")
        return

    # Confirmation Check
    print(" ")
    confirm = input(
        f"WARNING: Are you sure you want to rename '{old_group_name}' to '{new_group_name}'? (yes/no): "
    ).strip().lower()
    if confirm != "yes":
        print("Editing canceled.")
        return

    try:
        old_group_path.rename(new_group_path)
        print(f"\nSuccess! Renamed group folder to: {new_group_path}")
    except OSError as e:
        print(f"Error: Could not rename folder. {e}")


def _edit_type():
    """
    Renames an existing type file within a group folder.
    """
    target_group = input("Which group folder is the type file in? ").strip().lower()
    group_path = TARGET_DIRECTORY / target_group
    if not group_path.exists() or not group_path.is_dir():
        print(f"ERROR: The group folder '{target_group}' does not exist.")
        return

    old_type_name = input("Enter the name of the type file to rename: ").strip().lower()
    if not old_type_name:
        print("ERROR: File name cannot be empty.")
        return
    if not old_type_name.endswith(".csv"):
        old_type_name += ".csv"

    old_file_path = group_path / old_type_name
    if not old_file_path.exists() or not old_file_path.is_file():
        print(f"ERROR: The file '{old_type_name}' does not exist in '{target_group}'.")
        return

    new_type_name = input("Enter the NEW name for this type file: ").strip().lower()
    if not new_type_name:
        print("ERROR: New file name cannot be empty.")
        return
    if not new_type_name.endswith(".csv"):
        new_type_name += ".csv"

    new_file_path = group_path / new_type_name
    if new_file_path.exists():
        print(f"ERROR: A file named '{new_type_name}' already exists in '{target_group}'.")
        return

    # Confirmation Check
    print(" ")
    confirm = input(
        f"WARNING: Are you sure you want to rename '{old_type_name}' to '{new_type_name}'? (yes/no): "
    ).strip().lower()
    if confirm != "yes":
        print("Editing canceled.")
        return

    try:
        old_file_path.rename(new_file_path)
        print(f"\nSuccess! Renamed type file to: {new_file_path}")
    except OSError as e:
        print(f"Error: Could not rename file. {e}")

def _edit_entry():
    """
    Edits all parameters of an entry with active validation filters and locks processing.
    """
    target_group = input("Which group folder is the type file in? ").strip().lower()
    group_path = TARGET_DIRECTORY / target_group
    if not group_path.exists() or not group_path.is_dir():
        print(f"ERROR: The group folder '{target_group}' does not exist.")
        return

    target_file = input("Which type file would you like to edit an entry in? ").strip().lower()
    if not target_file:
        print("ERROR: File name cannot be empty.")
        return
    if not target_file.endswith(".csv"):
        target_file += ".csv"

    file_path = group_path / target_file
    if not file_path.exists() or not file_path.is_file():
        print(f"ERROR: The file '{target_file}' does not exist in '{target_group}'.")
        return

    entry_name = input("Enter the 'Name' (Common Name) of the entry you want to edit: ").strip().lower()
    if not entry_name:
        print("ERROR: Entry name cannot be empty.")
        return

    try:
        df = pd.read_csv(file_path)
    except Exception as e:
        print(f"ERROR: Could not read file. {e}")
        return

    match_mask = df['Name'].astype(str).str.strip().str.lower() == entry_name
    if not match_mask.any():
        print(f"ERROR: Entry '{entry_name}' not found in '{target_file}'.")
        return

    idx = df[match_mask].index[0]


    print(f"\n--- Editing Entry: '{entry_name.upper()}' ---")
    print("Leave field blank and press Enter to keep current value.\n")

    scoring_columns = [
        "availability", "expense", "environmental control", "required space", "dietary complexity",
        "time commitment", "vet availability", "hardiness", "intelligence", "handling",
        "bonding", "danger", "destructiveness", "noise", "odor", "cleanliness", "activity",
        "coolness", "corey", "kathryn"
    ]

    for col in df.columns:
        if col == "Overall Score":
            continue

        current_val = df.at[idx, col]
        col_lower = col.lower()

        # Visual metric layout interceptor loops
        if col_lower in scoring_columns:
            print(" ")
            scale_func_name = f"{col_lower.replace(' ', '')}_scale"
            
            if col_lower == "environmental control":
                scale_func_name = "env_scale"
            elif col_lower == "required space":
                scale_func_name = "space_scale"
            elif col_lower == "dietary complexity":
                scale_func_name = "diet_scale"
            elif col_lower == "time commitment":
                scale_func_name = "time_scale"
            elif col_lower == "vet availability":
                scale_func_name = "vet_scale"
            elif col_lower == "intelligence":
                scale_func_name = "intelligence_scale"
            elif col_lower == "destructiveness":
                scale_func_name = "destruct_scale"
            elif col_lower == "cleanliness":
                scale_func_name = "clean_scale"
            elif col_lower == "activity":
                scale_func_name = "active_scale"
            elif col_lower == "coolness":
                scale_func_name = "cool_scale"
            elif col_lower == "hardiness":
                scale_func_name = "hardy_scale"
            elif col_lower == "bonding":
                scale_func_name = "bond_scale"

            if hasattr(text, scale_func_name):
                getattr(text, scale_func_name)()

            # Direct to the custom bounds metric evaluation loop
            new_val = _get_validated_edit_score(f"{col} [{current_val}]: ", current_val)
        else:
            # Text/string properties
            new_val = input(f"{col} [{current_val}]: ").strip()

        if new_val != "":
            df.at[idx, col] = new_val.lower()

    weights = {
        "Availability": 0.50 / 6, "Expense": 0.50 / 6, "Activity": 0.50 / 6,
        "Coolness": 0.50 / 6, "Corey": 0.50 / 6, "Kathryn": 0.50 / 6,
        "Environmental Control": 0.35 / 8, "Time Commitment": 0.35 / 8, "Hardiness": 0.35 / 8,
        "Handling": 0.35 / 8, "Bonding": 0.35 / 8, "Danger": 0.35 / 8,
        "Destructiveness": 0.35 / 8, "Odor": 0.35 / 8,
        "Required Space": 0.15 / 6, "Dietary Complexity": 0.15 / 6, "Vet Availability": 0.15 / 6,
        "Intelligence": 0.15 / 6, "Noise": 0.15 / 6, "Cleanliness": 0.15 / 6
    }

    print("\nRecalculating overall scores and re-sorting entries...")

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

    print(" ")
    confirm = input(f"WARNING: Are you sure you want to save modifications? (yes/no): ").strip().lower()
    if confirm != "yes":
        print("Editing canceled.")
        return

    try:
        df.to_csv(file_path, index=False)
        print(f"\nSuccess! Updated entry and safely re-sorted entries inside: {file_path}")
    except PermissionError:
        print(f"\nCRITICAL ERROR: Save failed! The spreadsheet file '{target_file}' is currently locked because it's open in Excel. Close the sheet and rerun this transaction.")
    except Exception as e:
        print(f"Error: Could not update and save the file. {e}")
