"""
P.R.P main menu module.
"""
import sys
from enum import Enum

from add import _add
from delete import _delete
from display import _display
from edit import _edit
from move import _move
from text import first_choice_options


class _FirstChoice(Enum):
    """
    Defines allowable inputs for the main menu option.
    """
    ADD = "add"
    DELETE = "delete"
    EDIT = "edit"
    MOVE = "move"
    VIEW = "view"
    EXIT = "exit"


def main():
    """
    Runs the main menu loop.
    """
    while True:
        print(" ")
        print("Welcome to the P.R.P database!")
        first_choice_options()
        print(" ")
        first_choice = input("What would you like to do? ").strip().lower()

        try:
            first_choice = _FirstChoice(first_choice)

            if first_choice == _FirstChoice.ADD:
                print(" ")
                print("You have chosen to ADD.")
                _add()

            elif first_choice == _FirstChoice.DELETE:
                print(" ")
                print("You have chosen to DELETE.")
                _delete()

            elif first_choice == _FirstChoice.EDIT:
                print(" ")
                print("You have chosen to EDIT.")
                _edit()

            elif first_choice == _FirstChoice.MOVE:
                print(" ")
                print("You have chosen to MOVE.")
                _move()

            elif first_choice == _FirstChoice.VIEW:
                print(" ")
                print("You have chosen to VIEW.")
                _display()

            elif first_choice == _FirstChoice.EXIT:
                print("\nClosing the P.R.P database. Goodbye!")
                sys.exit(0)

        except ValueError:
            valid_options = ", ".join([c.value for c in _FirstChoice])
            print(f"Error: Invalid Choice. Please choose from: {valid_options}")


if __name__ == "__main__":
    main()
