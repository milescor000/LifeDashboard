"""
P.R.P adding module with robust data validation and permission checks.
"""
from enum import Enum

import pandas as pd

import text
from directory import TARGET_DIRECTORY


class _SecondChoiceAdd(Enum):
    """
    Defines allowable inputs for add menu options.
    """
    GROUP = "group"
    TYPE = "type"
    ENTRY = "entry"


def _add():
    """
    Runs the add menu and functionality.
    """
    text.second_choice_add_options()
    print(" ")
    second_choice = input("What would you like to add? ").strip().lower()

    try:
        second_choice = _SecondChoiceAdd(second_choice)

        if second_choice == _SecondChoiceAdd.GROUP:
            print(" ")
            print("You have chosen to ADD a GROUP folder.")
            _add_group()

        elif second_choice == _SecondChoiceAdd.TYPE:
            print(" ")
            print("You have chosen to ADD a TYPE file.")
            _add_type()

        elif second_choice == _SecondChoiceAdd.ENTRY:
            print(" ")
            print("You have chosen to ADD an ENTRY.")
            _add_entry()

    except ValueError:
        valid_options = ", ".join([c.value for c in _SecondChoiceAdd])
        print(f"Error: Invalid Choice. Please choose from: {valid_options}")


def _get_score_input(prompt_text):
    """
    Ensures input is a valid numeric score between 1.0 and 5.0.
    """
    while True:
        val = input(prompt_text).strip()
        try:
            score = float(val)
            if 1.0 <= score <= 5.0:
                return score
            print("ERROR: Score must be a number between 1 and 5.")
        except ValueError:
            print("ERROR: Invalid selection. Please enter a number (e.g., 3 or 4.5).")


def _add_group():
    """
    Adds new group folder.
    """
    target_group = input("Enter the name of the new group folder: ").strip().lower()
    if not target_group:
        print("ERROR: Folder name cannot be empty.")
        return

    group_path = TARGET_DIRECTORY / target_group
    try:
        group_path.mkdir(parents=True, exist_ok=True)
        print(f"Success! Created new group folder at: {group_path}")
    except OSError as e:
        print(f"Error: Could not create folder. {e}")


def _add_type():
    """
    Adds new type file to an existing group folder.
    """
    target_group = input("Which group folder should this type file go into? ").strip().lower()
    group_path = TARGET_DIRECTORY / target_group
    if not group_path.exists() or not group_path.is_dir():
        print(f"ERROR: The group folder '{target_group}' does not exist.")
        return

    target_file = input("Enter the name of the new type file: ").strip().lower()
    if not target_file:
        print("ERROR: File name cannot be empty.")
        return
    if not target_file.endswith(".csv"):
        target_file += ".csv"

    file_path = group_path / target_file
    columns_list = [
        "Name", "Scientific Name", "Area of Origin", "Lifespan", "Size", "Diet",
        "Active Period", "Habitat Footprint", "Social Requirements", "Average CBB Cost",
        "Average Setup Cost", "Average Monthly Cost", "Average Daily Time", "Pros", "Cons",
        "Availability", "Expense", "Environmental Control", "Required Space", "Dietary Complexity",
        "Time Commitment", "Vet Availability", "Hardiness", "Intelligence", "Handling",
        "Bonding", "Danger", "Destructiveness", "Noise", "Odor", "Cleanliness", "Activity",
        "Coolness", "Corey", "Kathryn", "Overall Score"
    ]
    try:
        df = pd.DataFrame(columns=columns_list)
        df.to_csv(file_path, index=False)
        print(f"Success! Created new type file at: {file_path}")
    except PermissionError:
        print(f"CRITICAL ERROR: Cannot create file '{target_file}'. The file or directory is locked or permissions are restricted.")
    except OSError as e:
        print(f"Error: Could not create file using pandas. {e}")


def _add_entry():
    """
    Adds new entry to an existing type file with added data validation safety checks.
    """
    target_group = input("Which group folder is the type file in? ").strip().lower()
    group_path = TARGET_DIRECTORY / target_group
    if not group_path.exists() or not group_path.is_dir():
        print(f"ERROR: The group folder '{target_group}' does not exist.")
        return

    target_file = input("Which type file would you like to add an entry to? ").strip().lower()
    if not target_file:
        print("ERROR: File name cannot be empty.")
        return
    if not target_file.endswith(".csv"):
        target_file += ".csv"

    file_path = group_path / target_file
    if not file_path.exists() or not file_path.is_file():
        print(f"ERROR: The file '{target_file}' does not exist in '{target_group}'.")
        return

    print(f"\n--- Creating New Entry for {target_file.replace('.csv', '').upper()} ---")

    # 1. Identity & Origin
    name = input("Common Name: ").strip().lower()
    if not name:
        print("ERROR: Entry common name cannot be empty.")
        return
        
    sci_name = input("Scientific Name: ").strip().lower()
    origin = input("Where is this animal found in the wild? ").strip().lower()

    # 2. General Biology
    lifespan = input("Expected Lifespan (Years): ").strip().lower()
    size = input("Average Adult Size (Inches): ").strip().lower()
    diet = input("Dietary Options: ").strip().lower()
    active_period = input("Active Period: ").strip().lower()

    # 3. Husbandry Practices
    habitat = input("Minimum Habitat Size: ").strip().lower()
    social = input("Social Requirements: ").strip().lower()

    # 4. Financial Costs
    cbb_cost = input("Average Captive Bred Baby (CBB) Cost: ").strip().lower()
    setup_cost = input("Average Initial Setup Cost: ").strip().lower()
    monthly_cost = input("Estimated Monthly Upkeep Cost: ").strip().lower()
    daily_time = input("Average Daily Time Commitment (Hours): ").strip().lower()

    # 5. Quick Summaries
    pros = input("Pros of keeping this animal: ").strip().lower()
    cons = input("Cons of keeping this animal: ").strip().lower()

    # 6. Scoring Categories with forced validation loops
    print(" ")
    text.availability_scale()
    availability = _get_score_input("Availability Score (?/5): ")
    print(" ")
    text.expense_scale()
    expense = _get_score_input("Expense Score (?/5): ")
    print(" ")
    text.env_scale()
    env_control = _get_score_input("Environmental Control Score (?/5): ")
    print(" ")
    text.space_scale()
    space_req = _get_score_input("Required Space Score (?/5): ")
    print(" ")
    text.diet_scale()
    diet_complex = _get_score_input("Dietary Complexity Score (?/5): ")
    print(" ")
    text.time_scale()
    time_commit = _get_score_input("Time Commitment Score (?/5): ")
    print(" ")
    text.vet_scale()
    vet_avail = _get_score_input("Vet Availability Score (?/5): ")
    print(" ")
    text.hardy_scale()
    hardiness = _get_score_input("Hardiness Score (?/5): ")
    print(" ")
    text.intelligence_scale()
    intelligence = _get_score_input("Intelligence Score (?/5): ")
    print(" ")
    text.handling_scale()
    handling = _get_score_input("Handling Score (?/5): ")
    print(" ")
    text.bond_scale()
    bonding = _get_score_input("Bonding Score (?/5): ")
    print(" ")
    text.danger_scale()
    danger = _get_score_input("Danger Score (?/5): ")
    print(" ")
    text.destruct_scale()
    destructiveness = _get_score_input("Destructiveness Score (?/5): ")
    print(" ")
    text.noise_scale()
    noise = _get_score_input("Noise Score (?/5): ")
    print(" ")
    text.odor_scale()
    odor = _get_score_input("Odor Score (?/5): ")
    print(" ")
    text.clean_scale()
    cleanliness = _get_score_input("Cleanliness Score (?/5): ")
    print(" ")
    text.active_scale()
    activity = _get_score_input("Activity Score (?/5): ")
    print(" ")
    text.cool_scale()
    coolness = _get_score_input("Coolness Score (?/5): ")
    print(" ")
    text.corey_scale()
    corey = _get_score_input("Corey Score (?/5): ")
    print(" ")
    text.kathryn_scale()
    kathryn = _get_score_input("Kathryn Score (?/5): ")

    # 7. Weighted Overall Score Calculation
    weights = {
        "Availability": 0.50 / 6, "Expense": 0.50 / 6, "Activity": 0.50 / 6,
        "Coolness": 0.50 / 6, "Corey": 0.50 / 6, "Kathryn": 0.50 / 6,
        "Environmental Control": 0.35 / 8, "Time Commitment": 0.35 / 8, "Hardiness": 0.35 / 8,
        "Handling": 0.35 / 8, "Bonding": 0.35 / 8, "Danger": 0.35 / 8,
        "Destructiveness": 0.35 / 8, "Odor": 0.35 / 8,
        "Required Space": 0.15 / 6, "Dietary Complexity": 0.15 / 6, "Vet Availability": 0.15 / 6,
        "Intelligence": 0.15 / 6, "Noise": 0.15 / 6, "Cleanliness": 0.15 / 6
    }

    scores_map = {
        "Availability": availability, "Expense": expense, "Environmental Control": env_control,
        "Required Space": space_req, "Dietary Complexity": diet_complex, "Time Commitment": time_commit,
        "Vet Availability": vet_avail, "Hardiness": hardiness, "Intelligence": intelligence,
        "Handling": handling, "Bonding": bonding, "Danger": danger, "Destructiveness": destructiveness,
        "Noise": noise, "Odor": odor, "Cleanliness": cleanliness, "Activity": activity,
        "Coolness": coolness, "Corey": corey, "Kathryn": kathryn
    }

    total_score = 0.0
    for score_col, weight in weights.items():
        total_score += scores_map[score_col] * weight
    overall_score = round(total_score, 4)

    # 8. Build Entry Dictionary
    new_entry = {
        "Name": name, "Scientific Name": sci_name, "Area of Origin": origin, "Lifespan": lifespan,
        "Size": size, "Diet": diet, "Active Period": active_period, "Habitat Footprint": habitat,
        "Social Requirements": social, "Average CBB Cost": cbb_cost, "Average Setup Cost": setup_cost,
        "Average Monthly Cost": monthly_cost, "Average Daily Time": daily_time, "Pros": pros, "Cons": cons,
        "Availability": availability, "Expense": expense, "Environmental Control": env_control,
        "Required Space": space_req, "Dietary Complexity": diet_complex, "Time Commitment": time_commit,
        "Vet Availability": vet_avail, "Hardiness": hardiness, "Intelligence": intelligence,
        "Handling": handling, "Bonding": bonding, "Danger": danger, "Destructiveness": destructiveness,
        "Noise": noise, "Odor": odor, "Cleanliness": cleanliness, "Activity": activity,
        "Coolness": coolness, "Corey": corey, "Kathryn": kathryn, "Overall Score": overall_score
    }

    try:
        df = pd.read_csv(file_path)
    except Exception as e:
        print(f"Error: Could not read existing file using pandas. {e}")
        return

    # Check for duplicate common names
    df['Name'] = df['Name'].astype(str).str.strip().str.lower()
    if name in df['Name'].values:
        print(f"ERROR: An entry with the name '{name}' already exists in '{target_file}'.")
        return

    # Append entry, sort, and save
    new_row_df = pd.DataFrame([new_entry])
    df = pd.concat([df, new_row_df], ignore_index=True)
    df = df.sort_values(by="Overall Score", ascending=False)

    try:
        df.to_csv(file_path, index=False)
        print(f"\nSuccess! Added entry '{name}' into {file_path} and dynamically re-sorted data.")
    except PermissionError:
        print(f"\nCRITICAL ERROR: Save failed! The file '{target_file}' is currently open in Microsoft Excel or another viewer. Close it and try again.")
    except Exception as e:
        print(f"Error: Could not update the file with the new entry. {e}")
