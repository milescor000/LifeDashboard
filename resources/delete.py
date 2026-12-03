"""
P.R.P deleting module with spreadsheet write-lock guards.
"""
import shutil
from enum import Enum
import pandas as pd

import text
from directory import TARGET_DIRECTORY


class _SecondChoiceDelete(Enum):
    """
    Defines allowable inputs for delete menu options.
    """
    GROUP = "group"
    TYPE = "type"
    ENTRY = "entry"


def _delete():
    """
    Runs the delete menu and functionality.
    """
    text.second_choice_delete_options()
    print(" ")
    second_choice = input("What would you like to delete? ").strip().lower()

    try:
        second_choice = _SecondChoiceDelete(second_choice)

        if second_choice == _SecondChoiceDelete.GROUP:
            print(" ")
            print("You have chosen to DELETE a GROUP folder.")
            _delete_group()

        elif second_choice == _SecondChoiceDelete.TYPE:
            print(" ")
            print("You have chosen to DELETE a TYPE file.")
            _delete_type()

        elif second_choice == _SecondChoiceDelete.ENTRY:
            print(" ")
            print("You have chosen to DELETE an ENTRY.")
            _delete_entry()

    except ValueError:
        valid_options = ", ".join([c.value for c in _SecondChoiceDelete])
        print(f"Error: Invalid Choice. Please choose from: {valid_options}")


def _delete_group():
    """
    Deletes an existing group folder.
    """
    target_group = input("Enter the name of the group folder to delete: ").strip().lower()
    if not target_group:
        print("ERROR: Folder name cannot be empty.")
        return

    group_path = TARGET_DIRECTORY / target_group
    if not group_path.exists():
        print(f"ERROR: The group folder '{target_group}' does not exist.")
        return
    if not group_path.is_dir():
        print(f"ERROR: '{target_group}' is a file, not a folder.")
        return

    # Single Confirmation Check
    print(" ")
    confirm = input(
        f"WARNING: Are you sure you want to permanently delete the folder '{target_group}'"
        f" and all its contents? (yes/no): "
    ).strip().lower()
    if confirm != "yes":
        print("Deletion canceled.")
        return

    # Perform the deletion
    try:
        shutil.rmtree(group_path)
        print(f"\nSuccess! Permanently deleted group folder at: {group_path}")
    except PermissionError:
        print(f"\nCRITICAL ERROR: Folder deletion failed! One or more files inside '{target_group}' are open or locked by another application.")
    except OSError as e:
        print(f"Error: Could not delete folder. {e}")


def _delete_type():
    """
    Deletes an existing type file.
    """
    target_group = input("Which group folder is the type file in? ").strip().lower()
    group_path = TARGET_DIRECTORY / target_group
    if not group_path.exists() or not group_path.is_dir():
        print(f"ERROR: The group folder '{target_group}' does not exist.")
        return

    target_file = input("Enter the name of the type file to delete: ").strip().lower()
    if not target_file:
        print("ERROR: File name cannot be empty.")
        return
    if not target_file.endswith(".csv"):
        target_file += ".csv"

    file_path = group_path / target_file
    if not file_path.exists():
        print(f"ERROR: The file '{target_file}' does not exist in '{target_group}'.")
        return
    if not file_path.is_file():
        print(f"ERROR: '{target_file}' is a directory, not a file.")
        return

    # Confirmation Check
    print(" ")
    confirm = input(
        f"WARNING: Are you sure you want to permanently delete the file '{target_file}'? (yes/no): "
    ).strip().lower()
    if confirm != "yes":
        print("Deletion canceled.")
        return

    # Perform the deletion
    try:
        file_path.unlink()
        print(f"\nSuccess! Permanently deleted type file at: {file_path}")
    except PermissionError:
        print(f"\nCRITICAL ERROR: Purge failed! The file '{target_file}' is currently locked because it is open in Excel or another program.")
    except OSError as e:
        print(f"Error: Could not delete file. {e}")


def _delete_entry():
    """
    Deletes an entry from an existing type file using pandas.
    """
    target_group = input("Which group folder is the type file in? ").strip().lower()
    group_path = TARGET_DIRECTORY / target_group
    if not group_path.exists() or not group_path.is_dir():
        print(f"ERROR: The group folder '{target_group}' does not exist.")
        return

    target_file = input("Enter the name of the type file: ").strip().lower()
    if not target_file:
        print("ERROR: File name cannot be empty.")
        return
    if not target_file.endswith(".csv"):
        target_file += ".csv"

    file_path = group_path / target_file
    if not file_path.exists():
        print(f"ERROR: The file '{target_file}' does not exist in '{target_group}'.")
        return
    if not file_path.is_file():
        print(f"ERROR: '{target_file}' is a directory, not a file.")
        return

    entry_id = input("Enter the identifier or Common Name of the entry to delete: ").strip().lower()
    if not entry_id:
        print("ERROR: Entry identifier cannot be empty.")
        return

    try:
        df = pd.read_csv(file_path)
    except Exception as e:
        print(f"Error: Could not read file. {e}")
        return

    if df.empty:
        print(f"ERROR: The file '{target_file}' is empty.")
        return

    df['Name'] = df['Name'].astype(str).str.strip().str.lower()
    match_mask = df['Name'] == entry_id

    if not match_mask.any():
        print(f"ERROR: Entry '{entry_id}' not found in '{target_file}'.")
        return

    # Confirmation Check
    print(" ")
    confirm = input(
        f"WARNING: Are you sure you want to permanently delete entry '{entry_id}'? (yes/no): "
    ).strip().lower()
    if confirm != "yes":
        print("Deletion canceled.")
        return

    df = df[~match_mask]

    try:
        df.to_csv(file_path, index=False)
        print(f"\nSuccess! Permanently deleted entry '{entry_id}' from: {file_path}")
    except PermissionError:
        print(f"\nCRITICAL ERROR: Save failed! The spreadsheet file '{target_file}' is currently locked. Close Excel and try again.")
    except Exception as e:
        print(f"Error: Could not update file. {e}")
