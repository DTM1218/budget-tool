import csv
import datetime
import json
from typing import Dict, List

import click
from dateutil import parser
from dateutil.parser import parse

from budget.Budget import Budget, Period


def add_incomes(budget: Budget):
    """
    Calculates pay days for passed time, then adds the income to the budget sheet.
    """
    last_posting = budget.income.last_date
    if last_posting is None:
        inputValue = click.prompt(f"Happy New Year! Enter your last pay date of last year (mm-dd)")
        last_posting = parser.parse(inputValue)
        last_posting.replace(year=datetime.datetime.now().year - 1)
    pay_period = datetime.timedelta(weeks=2)
    while (new_posting := last_posting + pay_period) <= datetime.datetime.now():
        inputValue = click.prompt(f"Enter income for {new_posting.strftime('%b')} {new_posting.day}")
        if inputValue in ("end", "exit", "quit", "q"):
            print("Canceled income entry")
            break
        try:
            income = round(float(inputValue), 2)
            add_income(budget, income, new_posting)
            last_posting = new_posting
        except ValueError:
            pass


def add_income(budget, amount, pay_date):
    """
    Adds income amount to the budget sheet, accounting for expense distribution.
    """
    income = round(float(amount), 2)
    print(f"You hit a pay day: {income}!")
    remainder = distribute_income(budget, pay_date, income)
    if remainder > 0:
        print(f"Distribution complete!"
              f"You have ${remainder} left over for this paycheck, which is going into other.")
        budget["Other"].add_row(pay_date, "deposit", remainder)
    elif remainder < 0:
        print(f"Uh oh! You have exceeded expenses for this income. "
              f"Check to make sure you entered the right value, or you may need to pull from savings.")
    else:
        print("Surprisingly, all deposits have been covered!")
    budget.income.add_row(pay_date, "deposit", income)


def distribute_income(budget: Budget, posting: datetime, income: float) -> float:
    """
    Distributes income to expense sheets, returning the remaining money if applicable.
    If the deposit cannot cover the expense, it will cut off the amount and stop depositing.
    """
    remainder = income
    for category in budget.categories.values():
        for table in category.tables:
            expense = False
            if table.expense_period == Period.PER_CHECK:
                expense = True
            elif table.expense_period == Period.FIRST_CHECK and posting.day <= 14:
                # the 14th is the last possible day of a first paycheck
                expense = True
            elif table.expense_period == Period.SECOND_CHECK and 14 < posting.day <= 28:
                # the 15-28th are the possible days of a second paycheck
                expense = True
            elif table.expense_period == Period.ANNUALLY and budget.income.last_date is None:
                # it's the new year if no last date exists
                expense = True
            if expense and remainder > 0:
                remainder -= round(table.expense_value, 2)
                expense_paid = round(table.expense_value, 2)
                if remainder < 0:
                    # Reduces expense paid in the event that expenses outweigh income
                    expense_paid += remainder
                    break
                table.add_row(posting, "deposit", expense_paid)
    return round(remainder, 2)


def load_summary(budget: Budget, filename):
    """
    Reads a CSV file with an account summary, useful for automating transactions.
    It will cache titles and determine relevant tables from previously known information.
    """
    cached_titles = json_read("cached_titles.json")
    cached_tables = json_read("cached_tables.json")
    if filename is None:
        filename = "summary.csv"
    with (open(filename, newline='') as csvfile):
        rows: List[Dict[str, str]] = list(csv.DictReader(csvfile, fieldnames=("date", "value", "flags", "misc", "old")))
        for row in reversed(rows):
            if (title := cached_titles.get(row["old"])) is None:
                title = click.prompt(
                    f"Item: {row['date']} {row['old']} {row['value']}\nEnter the item's title:",
                    default="skip",
                    prompt_suffix="\n(enter 'skip' or nothing to ignore, 'exit' to end input)"
                )
            amount = row["value"]
            pay_date = parse(row["date"])

            if title.lower() == "exit":
                break

            cached_titles[row["old"]] = title
            if title.lower() == "deposit":
                add_income(budget, amount, pay_date)
            elif title.lower() != "skip":
                attempting = True
                while attempting:
                    if ((categorySplit := cached_tables.get(title)) is None and
                            (categorySplit := budget.search_category(title)) is None):
                        category: str = click.prompt("Enter the category for the item")
                        categorySplit: tuple = tuple(category.split("/"))
                    table = budget[categorySplit]
                    cached_tables[title] = categorySplit
                    if table is not None:
                        payment = round(float(amount), 2)
                        table.add_row(pay_date, title, payment)
                        attempting = False
                    else:
                        print("Could not find category!")
    json_write("cached_titles.json", cached_titles)
    json_write("cached_tables.json", cached_tables)


def json_read(filename: str):
    try:
        with open(filename) as f_in:
            return json.load(f_in)
    except FileNotFoundError:
        data = {}
        json_write(filename, data)
        return data


def json_write(filename: str, data: dict):
    with open(filename, "w+") as f:
        json.dump(data, f, indent=4)
