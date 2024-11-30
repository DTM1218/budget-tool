import datetime

import click
from dateutil import parser

from budget.Budget import Budget, Period


def add_incomes(budget: Budget):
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
            remainder = distribute_income(budget, new_posting, income)
            if remainder > 0:
                print(f"Money deposited, you have ${remainder} left over for this paycheck.")
            elif remainder < 0:
                print(f"Uh oh! You have exceeded expenses for this income. "
                      f"Check to make sure you entered the right value, or you may need to pull from savings.")
            budget.income.add_row(new_posting, "deposit", income)
            last_posting = new_posting
        except ValueError:
            pass


def distribute_income(budget: Budget, posting: datetime, income: float) -> float:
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
                table.add_row(posting, "deposit", expense_paid)
    return round(remainder, 2)
