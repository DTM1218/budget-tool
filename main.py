import click

from icloud.auth_ops import authenticate
from icloud.file_ops import *
from budget.Budget import Budget
from budget.budget_ops import add_incomes, load_summary

icloud = authenticate()
budget = Budget(*get_numbers_file(icloud))

promptValues = {
    "income": lambda *a: add_incomes(budget),
    "summary": lambda filename=None: load_summary(budget, filename),
    "export": lambda name=None: budget.export(name),
}

while True:
    inputValue: str = click.prompt("Welcome to the budget tool!\n"
                                   "Enter 'income' to add incomes\n"
                                   "Enter 'summary' to load summary csv\n"
                                   "Enter 'export' to export data\n"
                                   "Enter anything else to exit")
    cmd, *args = inputValue.split(" ")
    if callback := promptValues.get(cmd.lower(), None):
        callback(*args)
    else:
        break
