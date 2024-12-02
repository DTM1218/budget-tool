import functools
import re
import warnings
from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum, auto
from typing import List, Dict, Tuple, Union, Optional

from more_itertools import first
from numbers_parser import Document, Sheet, Table, DateCell, EmptyCell, Cell


class Period(IntEnum):
    OPTIONAL = 0
    PER_CHECK = auto()
    FIRST_CHECK = auto()
    SECOND_CHECK = auto()
    ANNUALLY = auto()


str2Period = {
    'every check': Period.PER_CHECK,
    'per check': Period.PER_CHECK,
    '1st check': Period.FIRST_CHECK,
    '2nd check': Period.SECOND_CHECK,
    '/yr': Period.ANNUALLY,
    'annually': Period.ANNUALLY,
    'per year': Period.ANNUALLY,
}


def cell_number(cell: Cell) -> float:
    """Returns a float with the numerical value of the cell"""
    undecorated = re.sub(r"[$,]", r"", cell.formatted_value)
    return round(float(re.search(r"-?\d+(\.\d+)?|$", undecorated).group()), 2)


def cell_money(cell: Cell) -> str:
    """Returns a string with the money value of the cell"""
    return re.search(r"-?\$\d+(\.\d+)?|$", cell.formatted_value).group()


@dataclass(order=True, frozen=True)
class Record:
    """
        Read-Only records in a table that represent a cell.
        Only used for interfacing; use the parent table to add new records.
    """
    date: datetime
    title: str
    value: float
    prev_total: float
    new: bool = False

    def __str__(self):
        return (f"{self.date.strftime('%b')} {self.date.day}, {self.title}, "
                f"{self.value}, {self.total}")

    def __repr__(self):
        return str(self)

    @property
    def total(self):
        return round(self.value + self.prev_total, 2)


@dataclass(frozen=True)
class CategoryTable:
    """
        A table in a budget sheet with helper functions.
    """
    _data: Table
    __entries: List[Record] = field(default_factory=list)

    def __post_init__(self):
        empty_rows = []
        for row in self._data.rows()[2:]:
            dateInfo = first((cell.value for cell in row if isinstance(cell, DateCell)), None)
            if not isinstance(row[2], EmptyCell):
                self.__entries.append(Record(
                    date=dateInfo,
                    title=row[1].formatted_value,
                    value=cell_number(row[2]),
                    prev_total=self.prev_total
                ))
            else:
                empty_rows.append(row)
        for row in empty_rows:
            self._data.delete_row(1, self._data.rows().index(row))

    def __str__(self):
        name = self.name
        if rowCount := len(self.__entries):
            name += f" ({rowCount} rows)"
        if self.description:
            name += f", {self.description}"
        return name

    def __repr__(self):
        return str(self)

    def __getitem__(self, item: int) -> Record:
        return self.__entries[item]

    @property
    def rows(self) -> Tuple[Record, ...]:
        return tuple(self.__entries)

    @property
    def name(self) -> str:
        return self._data.name

    @property
    def description(self) -> str:
        return self._data.cell("B1").formatted_value

    @description.setter
    def description(self, value: str):
        self._data.write("B1", value)

    @functools.cached_property
    def init_value(self) -> float:
        return cell_number(self._data.cell("D2"))

    @property
    def expense(self) -> str:
        return self._data.cell("D1").formatted_value

    @functools.cached_property
    def expense_value(self) -> float:
        return cell_number(self._data.cell("D1"))

    @property
    def expense_period(self):
        if not self.expense:
            return Period.OPTIONAL
        return str2Period.get(self.expense.split(cell_money(self._data.cell("D1")), 1)[1].strip())

    @property
    def final_value(self):
        return round(self.init_value + sum(entry.value for entry in self.__entries), 2)

    @property
    def prev_total(self):
        return self.__entries[-1].total if self.__entries else self.init_value

    def add_row(self, date: datetime, title: str, value: float):
        self._data.add_row()
        self.__entries.append(Record(date, title, value, self.prev_total))
        self._data.write(-1, 0, date)
        self._data.set_cell_formatting(self._data.num_rows - 1, 0, "datetime", date_time_format="M/d")
        self._data.write(-1, 1, title)
        self._data.write(-1, 2, value)
        self._data.set_cell_formatting(self._data.num_rows - 1, 2, "currency", currency_code="USD")
        self._data.write(-1, 3, self.__entries[-1].total)
        self._data.set_cell_formatting(self._data.num_rows - 1, 3, "currency", currency_code="USD")


@dataclass(frozen=True)
class LoanTable(CategoryTable):
    def __str__(self):
        name = f"{self.name} ({self.loan_value})"
        if rowCount := len(self.rows):
            name += f" ({rowCount} rows)"
        if self.description:
            name += f", {self.description}"
        return name

    def __repr__(self):
        return str(self)

    @property
    def loan_value(self):
        return cell_number(self._data.cell("A1"))

    @loan_value.setter
    def loan_value(self, value: float):
        self._data.write("A1", value)


@dataclass(frozen=True)
class Category:
    """
        A sheet for a budget that can contain multiple tables, but usually is one.

        In practical applications, you will only use this as a table container.
    """
    _data: Sheet
    __tables: Dict[str, CategoryTable] = field(default_factory=dict)

    def __post_init__(self):
        for table in self._data.tables:
            self.add_table(table)

    def __str__(self):
        name = self.name
        if len(self.__tables) > 1:
            name += f" {tuple(table.name for table in self.__tables.values())}"
        return name

    def __repr__(self):
        return str(self)

    def __getitem__(self, item: Union[str, int]) -> Union[CategoryTable, Record, None]:
        """Return a table from a string, or a record on the main table from an int"""
        if isinstance(item, int):
            return self.main_table[item]
        return self.__tables.get(item)

    @property
    def main_table(self) -> CategoryTable:
        return self.__tables.get(self.name, first(self.__tables.values()))

    @property
    def name(self) -> str:
        return self._data.name

    @property
    def tables(self) -> Tuple[CategoryTable, ...]:
        return tuple(table for table in self.__tables.values())

    def add_table(self, table: Table):
        if table.name in self.__tables:
            warnings.warn("add_table: Table with the name already exists! Ignoring request.")
        else:
            # it's a loan if we have a value in the first row and column
            if table.cell("A1").value is not None:
                self.__tables[table.name] = LoanTable(table)
            else:
                self.__tables[table.name] = CategoryTable(table)


@dataclass(order=True, frozen=True)
class IncomeRecord:
    """
        Read-Only records in a table that represent a cell.
        Only used for interfacing; use the parent table to add new records.
    """
    date: datetime
    title: str
    value: float

    def __str__(self):
        return (f"{self.date.strftime('%b')} {self.date.day}, {self.title}, "
                f"{self.value}")

    def __repr__(self):
        return str(self)


@dataclass(frozen=True)
class Income:
    """
        A table in a budget sheet with helper functions.
    """
    _data: Table
    __entries: List[IncomeRecord] = field(default_factory=list)

    def __post_init__(self):
        empty_rows = []
        for row in self._data.rows()[2:]:
            dateInfo = first((cell.value for cell in row if isinstance(cell, DateCell)), None)
            if not isinstance(row[0], EmptyCell):
                self.__entries.append(IncomeRecord(
                    date=dateInfo,
                    title=row[1].formatted_value,
                    value=cell_number(row[2])
                ))
            else:
                empty_rows.append(row)
        for row in empty_rows:
            self._data.delete_row(1, self._data.rows().index(row))

    def __getitem__(self, item: int) -> IncomeRecord:
        return self.__entries[item]

    @property
    def rows(self) -> Tuple[IncomeRecord, ...]:
        return tuple(self.__entries)

    def add_row(self, date: datetime, title: str, value: float):
        self._data.add_row()
        self.__entries.append(IncomeRecord(date, title, value))
        self._data.write(-1, 0, date)
        self._data.set_cell_formatting(self._data.num_rows - 1, 0, "datetime", date_time_format="M/d")
        self._data.write(-1, 1, title)
        self._data.write(-1, 2, value)
        self._data.set_cell_formatting(self._data.num_rows - 1, 2, "currency", currency_code="USD")

    @property
    def last_date(self) -> datetime:
        return self.__entries[-1].date if self.__entries else None


@dataclass(unsafe_hash=True)
class Budget:
    _data: Document
    __file_name: str
    __cats: Dict[str, Category] = field(default_factory=dict)
    __income: Income = field(default=None, init=False)

    def __post_init__(self):
        for sheet in self._data.sheets:
            if self.__income is None and "income" in sheet.name.lower():
                self.__income = Income(sheet.tables[0])
                continue
            self.__cats[sheet.name] = Category(sheet)

    def __getitem__(self, item: Union[str, Tuple[str]]) -> Union[CategoryTable, None]:
        """Return a category's main table from one string, or a specific table from two strings"""
        if isinstance(item, tuple):
            if len(item) == 2:
                cat = self.__cats.get(item[0])
                return cat[item[1]] if cat is not None else None
            else:
                item = item[0]
        return self.__cats[item].main_table if item in self.__cats else None

    @property
    def income(self) -> Income:
        return self.__income

    @property
    def categories(self) -> Dict[str, Category]:
        return self.__cats

    def add_table(self, category: str, tables: List[Tuple[str, float, Optional[float]]]):
        def add_sheet_data(s, init, loan):
            _table: Table = s.tables[-1]
            _table.num_header_cols = 0
            _table.write("B2", "Initial value")
            _table.write("D2", init)
            _table.set_cell_formatting("D2", "currency", currency_code="USD")
            if loan:
                _table.write("A1", loan)
                _table.set_cell_formatting("A1", "currency", currency_code="USD")

        if category in self.__cats:
            sheet: Sheet = [s for s in self._data.sheets if s.name == category][0]
            for table_name, init_value, init_loan in tables:
                table = sheet.add_table(table_name, x=440 * len(sheet.tables), y=0, num_rows=2, num_cols=4)
                add_sheet_data(sheet, init_value, init_loan)
                self.__cats[category].add_table(table)
        else:
            self._data.add_sheet(category, tables[0][0], num_rows=2, num_cols=4)
            sheet: Sheet = self._data.sheets[-1]

            add_sheet_data(sheet, tables[0])
            for table_name, init_value, init_loan in tables[1:]:
                sheet.add_table(table_name, x=440 * len(sheet.tables), y=0, num_rows=2, num_cols=4)
                add_sheet_data(sheet, init_value, init_loan)
            self.__cats[category] = Category(sheet)

    def search_category(self, keyword: str) -> Union[Tuple[str, str], None]:
        """
        Searches budget table for a category/table that matches or contains a provided keyword.
        Returns the first category and table name if applicable, None if not found.
        """
        for category in self.categories.values():
            for table in category.tables:
                if keyword.lower() == table.name.lower():
                    return category.name, table.name
                for row in table.rows:
                    if keyword.lower() == row.title.lower():
                        return category.name, table.name
        return None

    def export(self, file: str = None):
        self._data.save(file if file is not None else self.__file_name)
        print("Export complete!")
