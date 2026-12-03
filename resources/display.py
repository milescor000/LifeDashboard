"""
P.R.P viewing and reporting module with automated grid-density rendering.
"""
from enum import Enum
import pandas as pd

import text
from directory import TARGET_DIRECTORY


class _SecondChoiceDisplay(Enum):
    """
    Defines allowable inputs for display menu options.
    """
    TOP = "top"
    FILE = "file"
    COMBINED = "combined"
    ENTRY = "entry"


def _display():
    """
    Runs the display menu and functionality.
    """
    text.second_choice_view_options()
    print(" ")
    second_choice = input("What would you like to view? ").strip().lower()

    try:
        second_choice = _SecondChoiceDisplay(second_choice)

        if second_choice == _SecondChoiceDisplay.TOP:
            print(" ")
            print("You have chosen to view the TOP 64 entries globally.")
            _display_top_64()

        elif second_choice == _SecondChoiceDisplay.FILE:
            print(" ")
            print("You have chosen to view a TYPE file scoreboard.")
            _display_type_file()

        elif second_choice == _SecondChoiceDisplay.COMBINED:
            print(" ")
            print("You have chosen to view all files COMBINED in a group folder.")
            _display_combined_group()

        elif second_choice == _SecondChoiceDisplay.ENTRY:
            print(" ")
            print("You have chosen to view a SINGLE ENTRY profile card.")
            _display_single_entry()

    except ValueError:
        valid_options = ", ".join([c.value for c in _SecondChoiceDisplay])
        print(f"Error: Invalid Choice. Please choose from: {valid_options}")


def _print_summary_scoreboard(df, title_text, include_source=False):
    """
    Renders a unified, high-density scoreboard grid to the terminal window.
    """
    df = df.reset_index(drop=True)
    print(f"\n=================== {title_text.upper()} ===================")
    
    scoreboard_rows = []
    for idx, row in df.iterrows():
        entry_data = {
            "Rank": idx + 1,
            "Animal Name": str(row.get('Name', 'Unknown')).title(),
            "Score": row.get('Overall Score', 'N/A')
        }
        if include_source and 'Source Type' in row:
            entry_data["Source File"] = f"{row.get('Source Type', 'n/a')}.csv"
            
        scoreboard_rows.append(entry_data)
        
    print(pd.DataFrame(scoreboard_rows).to_string(index=False))
    print("=======================================================================")


def _print_profile_card(row, source_filename=None):
    """
    Prints an isolated vertical profile card for a single animal entry matching the user's exact specification.
    """
    animal_name = str(row.get('Name', 'Unknown')).upper()
    score = row.get('Overall Score', 'N/A')
    
    print(f"\nPROFILE: {animal_name} (Overall Score: {score})")
    print("────────────────────────────────────────────────────────────")
    print(f"  [Biology & Origin]")
    print(f"    • Scientific Name:    {row.get('Scientific Name', 'n/a')}")
    print(f"    • Area of Origin:     {row.get('Area of Origin', 'n/a')}")
    print(f"    • Lifespan / Size:    {row.get('Lifespan', 'n/a')} Years | {row.get('Size', 'n/a')} Inches")
    print(f"    • Diet / Active:      {row.get('Diet', 'n/a')} | {row.get('Active Period', 'n/a')}")
    print(f"\n  [Husbandry & Finances]")
    print(f"    • Enclosure Space:    {row.get('Habitat Footprint', 'n/a')}")
    print(f"    • Social Status:      {row.get('Social Requirements', 'n/a')}")
    print(f"    • Setup / Monthly:    ${row.get('Average Setup Cost', 'n/a')} / ${row.get('Average Monthly Cost', 'n/a')}")
    print(f"    • CBB / Daily Time:   ${row.get('Average CBB Cost', 'n/a')} / {row.get('Average Daily Time', 'n/a')} Hours")
    print(f"\n  [Summaries]")
    print(f"    • Pros: {row.get('Pros', 'n/a')}")
    print(f"    • Cons: {row.get('Cons', 'n/a')}")
    print(f"\n  [Priority Metric Metrics (1-5 Scale)]")
    print(f"    Availability: [{row.get('Availability', ' ')}]  Expense:     [{row.get('Expense', ' ')}]  Activity: [{row.get('Activity', ' ')}]")
    print(f"    Coolness:     [{row.get('Coolness', ' ')}]  Corey:       [{row.get('Corey', ' ')}]  Kathryn:  [{row.get('Kathryn', ' ')}]")
    print(f"\n  [Secondary Metric Metrics (1-5 Scale)]")
    print(f"    Env Control:  [{row.get('Environmental Control', ' ')}]  Time Commit: [{row.get('Time Commitment', ' ')}]  Hardiness: [{row.get('Hardiness', ' ')}]")
    print(f"    Handling:     [{row.get('Handling', ' ')}]  Bonding:     [{row.get('Bonding', ' ')}]  Danger:    [{row.get('Danger', ' ')}]")
    print(f"    Destructive:  [{row.get('Destructiveness', ' ')}]  Odor:        [{row.get('Odor', ' ')}]")
    print(f"\n  [Low Priority Metrics (1-5 Scale)]")
    print(f"    Space Req:    [{row.get('Required Space', ' ')}]  Diet Comp:   [{row.get('Dietary Complexity', ' ')}]  Vet Avail: [{row.get('Vet Availability', ' ')}]")
    print(f"    Intelligence: [{row.get('Intelligence', ' ')}]  Noise:       [{row.get('Noise', ' ')}]  Cleanly:   [{row.get('Cleanliness', ' ')}]")
    
    if source_filename:
        print(f"\n  • Source Location: {source_filename}")
    elif 'Source Type' in row:
        print(f"\n  • Source Location: {row.get('Source Type', 'n/a')}.csv")
    print("────────────────────────────────────────────────────────────")

def _display_top_64():
    """
    Aggregates all entries globally, displays and saves the top 64 highest scores.
    """
    all_dfs = []

    for group_dir in TARGET_DIRECTORY.iterdir():
        if group_dir.is_dir():
            for file_path in group_dir.glob("*.csv"):
                if file_path.name in ["combined_summary.csv", "top_64_global.csv"]:
                    continue
                try:
                    df = pd.read_csv(file_path)
                    if not df.empty:
                        df["Source Group"] = group_dir.name
                        df["Source Type"] = file_path.stem
                        all_dfs.append(df)
                except Exception as e:
                    print(f"Warning: Could not process file '{file_path.name}'. {e}")

    if not all_dfs:
        print("ERROR: No entries or CSV files found in any group folder.")
        return

    combined_df = pd.concat(all_dfs, ignore_index=True)
    
    if "Overall Score" not in combined_df.columns:
        print("ERROR: Missing 'Overall Score' column in dataset.")
        return

    combined_df["Overall Score"] = pd.to_numeric(combined_df["Overall Score"], errors="coerce")
    top_64_df = combined_df.sort_values(by="Overall Score", ascending=False).head(64)

    _print_summary_scoreboard(top_64_df, "TOP 64 GLOBAL ENTRIES", include_source=True)

    output_path = TARGET_DIRECTORY / "top_64_global.csv"
    try:
        top_64_df.to_csv(output_path, index=False)
        print(f"\nSuccess! Dynamically rebuilt and saved top 64 dataset to: {output_path}")
    except Exception as e:
        print(f"Error: Could not export top 64 CSV. {e}")


def _display_type_file():
    """
    Displays the summary scoreboard ranking of a specific type file.
    """
    target_group = input("Which group folder is the type file in? ").strip().lower()
    group_path = TARGET_DIRECTORY / target_group
    if not group_path.exists() or not group_path.is_dir():
        print(f"ERROR: The group folder '{target_group}' does not exist.")
        return

    target_file = input("Which type file would you like to view? ").strip().lower()
    if not target_file:
        print("ERROR: File name cannot be empty.")
        return
    if not target_file.endswith(".csv"):
        target_file += ".csv"

    file_path = group_path / target_file
    if not file_path.exists() or not file_path.is_file():
        print(f"ERROR: The file '{target_file}' does not exist in '{target_group}'.")
        return

    try:
        df = pd.read_csv(file_path)
        if df.empty:
            print(f"The file '{target_file}' is completely empty.")
            return

        if "Overall Score" in df.columns:
            df["Overall Score"] = pd.to_numeric(df["Overall Score"], errors="coerce")
            df = df.sort_values(by="Overall Score", ascending=False)

        _print_summary_scoreboard(df, f"RANKINGS FOR: {target_file.upper()}")
    except Exception as e:
        print(f"ERROR: Could not read file contents. {e}")


def _display_combined_group():
    """
    Merges all type files inside a specific group folder, prints a summary scoreboard, and saves a combined copy.
    """
    target_group = input("Enter the name of the group folder to combine and view: ").strip().lower()
    group_path = TARGET_DIRECTORY / target_group
    if not group_path.exists() or not group_path.is_dir():
        print(f"ERROR: The group folder '{target_group}' does not exist.")
        return

    group_dfs = []
    for file_path in group_path.glob("*.csv"):
        if file_path.name in ["combined_summary.csv", "top_64_global.csv"]:
            continue
        try:
            df = pd.read_csv(file_path)
            if not df.empty:
                # Cache the category name before fusing rows
                df["Source Type"] = file_path.stem
                group_dfs.append(df)
        except Exception as e:
            print(f"Warning: Skipping file '{file_path.name}'. {e}")

    if not group_dfs:
        print(f"ERROR: No valid data files found in group folder '{target_group}'.")
        return

    combined_group_df = pd.concat(group_dfs, ignore_index=True)
    if "Overall Score" in combined_group_df.columns:
        combined_group_df["Overall Score"] = pd.to_numeric(combined_group_df["Overall Score"], errors="coerce")
        combined_group_df = combined_group_df.sort_values(by="Overall Score", ascending=False)

    # Displays source category alongside names since multiple sheet elements are combined
    _print_summary_scoreboard(combined_group_df, f"COMBINED RANKINGS FOR: {target_group.upper()}", include_source=True)

    output_path = group_path / "combined_summary.csv"
    try:
        combined_group_df.to_csv(output_path, index=False)
        print(f"\nSuccess! Merged file saved inside group folder at: {output_path}")
    except Exception as e:
        print(f"Error: Could not save the combined group summary report. {e}")


def _display_single_entry():
    """
    Searches a specific type file for an animal and displays its detailed profile card.
    """
    target_group = input("Which group folder is the type file in? ").strip().lower()
    group_path = TARGET_DIRECTORY / target_group
    if not group_path.exists() or not group_path.is_dir():
        print(f"ERROR: The group folder '{target_group}' does not exist.")
        return

    target_file = input("Which type file contains the entry? ").strip().lower()
    if not target_file:
        print("ERROR: File name cannot be empty.")
        return
    if not target_file.endswith(".csv"):
        target_file += ".csv"

    file_path = group_path / target_file
    if not file_path.exists() or not file_path.is_file():
        print(f"ERROR: The file '{target_file}' does not exist in '{target_group}'.")
        return

    entry_name = input("Enter the 'Name' (Common Name) of the entry you want to view: ").strip().lower()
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

    # Extract the first matching entry row safely via position lookup dictionary series mapping
    selected_row = df[match_mask].iloc[0]
    _print_profile_card(selected_row, source_filename=target_file)
