from icloud.auth_ops import authenticate
from icloud.file_ops import *
from budget.Budget import Budget

icloud = authenticate()
budget = Budget(*get_numbers_file(icloud))
