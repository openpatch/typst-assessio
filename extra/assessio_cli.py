#!/usr/bin/env python3
"""
assessio CLI - Convenience commands for assessio-based Typst documents.

This helper can:
- generate an ODS grading sheet from an assessio document,
- apply scores from that ODS file back into the document,
- compile a PDF containing all student-specific rubrics.
"""

from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys
import threading
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import click
from odf import opendocument, table as odf_table, text as odf_text
from odf.config import ConfigItem, ConfigItemMapEntry, ConfigItemMapIndexed, ConfigItemSet
from odf.opendocument import OpenDocumentSpreadsheet
from odf.style import (
    ParagraphProperties,
    Style,
    TableCellProperties,
    TableColumnProperties,
    TableRowProperties,
    TextProperties,
)
from odf.table import Table, TableCell, TableColumn, TableRow
from odf.text import P


# ============================================================================
# Constants
# ============================================================================

CSV_DELIMITER = "\t"
TYPST_CMD = "typst"
FZF_CMD = "fzf"
QUERY_SCORE_ENTRIES_LABEL = "assessio-score-entries"
QUERY_GRADE_SCALE_LABEL = "assessio-grade-scale"
QUERY_GRADE_CONFIG_LABEL = "assessio-grade-config"
TYPST_PROJECT_FILE = "typst.toml"

# Column widths in cm
COL_WIDTH_NAME = "4.5cm"
COL_WIDTH_POINTS = "1.2cm"
COL_WIDTH_TOTAL = "1.8cm"
COL_WIDTH_PERCENT = "1.8cm"
COL_WIDTH_GRADE = "4cm"

# Row heights in cm
ROW_HEIGHT_STANDARD = "0.8cm"
ROW_HEIGHT_HEADER = "0.7cm"

# Colors
COLOR_HEADER_BG = "#E0E0E0"
COLOR_TOTAL_BG = "#D0E0FF"
COLOR_GRADE_BG = "#FFE0A0"

# Border style
BORDER_STYLE = "0.5pt solid #000000"

# Freeze pane settings
FREEZE_ROW_COUNT = 2
GUI_TEST_ENV = "ASSESSIO_GUI_TEST_MODE"
GUI_TEST_MARKER = "assessio: gui-mode"


class CLIError(RuntimeError):
    """Raised for user-facing CLI and GUI errors."""


# ============================================================================
# Data classes
# ============================================================================


@dataclass
class Student:
    """Represents a student with their personal information."""

    first_name: str
    last_name: str
    class_name: str = ""

    @property
    def full_name(self) -> str:
        """Returns the full name in 'Last name, First name' format."""

        return f"{self.last_name}, {self.first_name}"

    def __str__(self) -> str:
        return self.full_name


@dataclass
class ScoreEntry:
    """Represents one assessio score key and its maximum points."""

    key: str
    points: float

    @property
    def label(self) -> str:
        return self.key


@dataclass
class GradeLevel:
    """Represents a grade level with its minimum percentage."""

    grade: str
    min: float


@dataclass
class StudentScore:
    """Represents a student's entered scores and optional grade."""

    name: str
    scores: Dict[str, str]
    grade: Optional[str] = None


@dataclass
class Expectation:
    """Represents one assessio expectation with all its properties."""

    task: int
    part: Optional[str]
    group: Optional[str]
    description: str
    points: float
    label: Optional[str]
    idx: int
    order: int

    @property
    def key(self) -> str:
        """Returns the score key for this expectation."""
        if self.part:
            return f"{self.task}{self.part}"
        return str(self.task)

    @property
    def display_label(self) -> str:
        """Returns a displayable label for this expectation."""
        if self.part:
            return f"{self.task}{self.part}"
        return str(self.task)


# ============================================================================
# Style manager
# ============================================================================


class ODSStyleManager:
    """Manages ODF styles for the grading spreadsheet."""

    def __init__(self, doc: OpenDocumentSpreadsheet):
        self.doc = doc
        self._styles_created = False

    def create_all_styles(self) -> None:
        """Creates all required styles for the document."""

        if self._styles_created:
            return

        self._create_cell_styles()
        self._create_column_styles()
        self._create_row_styles()
        self._styles_created = True

    def _create_cell_styles(self) -> None:
        """Creates cell styles for headers, data, totals, and grades."""

        header_style = Style(name="HeaderStyle", family="table-cell")
        header_style.addElement(TextProperties(fontweight="bold"))
        header_style.addElement(
            TableCellProperties(
                backgroundcolor=COLOR_HEADER_BG,
                border=BORDER_STYLE,
                verticalalign="middle",
            )
        )
        header_style.addElement(ParagraphProperties(textalign="center"))
        self.doc.automaticstyles.addElement(header_style)

        name_header_style = Style(name="NameHeaderStyle", family="table-cell")
        name_header_style.addElement(TextProperties(fontweight="bold"))
        name_header_style.addElement(
            TableCellProperties(
                backgroundcolor=COLOR_HEADER_BG,
                border=BORDER_STYLE,
                verticalalign="middle",
            )
        )
        name_header_style.addElement(ParagraphProperties(textalign="left"))
        self.doc.automaticstyles.addElement(name_header_style)

        cell_style = Style(name="CellStyle", family="table-cell")
        cell_style.addElement(
            TableCellProperties(
                border=BORDER_STYLE,
                verticalalign="middle",
            )
        )
        self.doc.automaticstyles.addElement(cell_style)

        center_style = Style(name="CenterStyle", family="table-cell")
        center_style.addElement(
            TableCellProperties(
                border=BORDER_STYLE,
                verticalalign="middle",
            )
        )
        center_style.addElement(ParagraphProperties(textalign="center"))
        self.doc.automaticstyles.addElement(center_style)

        total_style = Style(name="TotalStyle", family="table-cell")
        total_style.addElement(TextProperties(fontweight="bold"))
        total_style.addElement(
            TableCellProperties(
                backgroundcolor=COLOR_TOTAL_BG,
                border=BORDER_STYLE,
                verticalalign="middle",
            )
        )
        total_style.addElement(ParagraphProperties(textalign="center"))
        self.doc.automaticstyles.addElement(total_style)

        grade_style = Style(name="GradeStyle", family="table-cell")
        grade_style.addElement(TextProperties(fontweight="bold"))
        grade_style.addElement(
            TableCellProperties(
                backgroundcolor=COLOR_GRADE_BG,
                border=BORDER_STYLE,
                verticalalign="middle",
            )
        )
        grade_style.addElement(ParagraphProperties(textalign="center"))
        self.doc.automaticstyles.addElement(grade_style)

    def _create_column_styles(self) -> None:
        """Creates column width styles."""

        column_configs = [
            ("ColName", COL_WIDTH_NAME),
            ("ColPoints", COL_WIDTH_POINTS),
            ("ColTotal", COL_WIDTH_TOTAL),
            ("ColPercent", COL_WIDTH_PERCENT),
            ("ColGrade", COL_WIDTH_GRADE),
        ]

        for name, width in column_configs:
            column_style = Style(name=name, family="table-column")
            column_style.addElement(TableColumnProperties(columnwidth=width))
            self.doc.automaticstyles.addElement(column_style)

    def _create_row_styles(self) -> None:
        """Creates row height styles."""

        row_style = Style(name="RowStyle", family="table-row")
        row_style.addElement(
            TableRowProperties(
                rowheight=ROW_HEIGHT_STANDARD,
                useoptimalrowheight="false",
            )
        )
        self.doc.automaticstyles.addElement(row_style)

        header_row_style = Style(name="HeaderRowStyle", family="table-row")
        header_row_style.addElement(
            TableRowProperties(
                rowheight=ROW_HEIGHT_HEADER,
                useoptimalrowheight="false",
            )
        )
        self.doc.automaticstyles.addElement(header_row_style)


# ============================================================================
# Utility functions
# ============================================================================


def debug_enabled() -> bool:
    """Returns whether debug output is enabled."""

    try:
        return bool(click.get_current_context().find_root().obj.get("debug", False))
    except Exception:
        return False


def project_root(typst_file: Path) -> Path:
    """Returns the Typst project root for a source file."""

    resolved = typst_file.resolve()
    for candidate in [resolved.parent, *resolved.parent.parents]:
        if (candidate / TYPST_PROJECT_FILE).exists():
            return candidate
    return resolved.parent


def run_command(cmd: List[str], error_message: str) -> subprocess.CompletedProcess:
    """Runs a command and raises a readable error on failure."""

    try:
        return subprocess.run(cmd, capture_output=True, text=True, check=True)
    except FileNotFoundError:
        raise CLIError(f"'{cmd[0]}' is not installed.") from None
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.strip() if exc.stderr else "command failed"
        raise CLIError(f"{error_message}: {detail}") from None


def query_typst(typst_file: Path, label: str) -> Any:
    """Executes a Typst query and returns the JSON result."""

    # root = project_root(typst_file)
    cmd = [
        TYPST_CMD,
        "eval",
        f'query(<{label}>).first().value',
        "--root",
        str(project_root(typst_file)),
        "--in",
        str(typst_file.resolve())
    ]
    result = run_command(cmd, f"Failed to query '{label}'")

    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise CLIError(f"Failed to parse JSON for '{label}': {exc}") from None


def query_typst_raw(typst_file: Path, expr: str) -> str:
    """Executes a Typst expression and returns the raw stdout."""

    cmd = [
        TYPST_CMD,
        "eval",
        expr,
        "--root",
        str(project_root(typst_file)),
        "--in",
        str(typst_file.resolve())
    ]
    result = run_command(cmd, f"Failed to evaluate expression")
    return result.stdout


def extract_text_from_typst_ast(ast_node: Any) -> str:
    """Extracts plain text from a Typst AST node."""
    if isinstance(ast_node, str):
        return ast_node
    if isinstance(ast_node, dict):
        if ast_node.get("func") == "text":
            return ast_node.get("text", "")
        elif ast_node.get("func") == "sequence":
            children = ast_node.get("children", [])
            return "".join(extract_text_from_typst_ast(child) for child in children)
        elif ast_node.get("func") == "space":
            return " "
        elif ast_node.get("func") == "smartquote":
            text = ast_node.get("text", "")
            double = ast_node.get("double", False)
            if double:
                return f'"{text}"'
            return f"'{text}'"
        else:
            # For other nodes, try to get text from children or fall back to empty
            children = ast_node.get("children", [])
            if children:
                return "".join(extract_text_from_typst_ast(child) for child in children)
            return ""
    if isinstance(ast_node, list):
        return "".join(extract_text_from_typst_ast(item) for item in ast_node)
    return str(ast_node)


def query_all_expectations(typst_file: Path) -> List[Expectation]:
    """Queries all individual expectations from an assessio Typst document."""
    try:
        # Query the expectations-state final value
        expr = 'import "@local/assessio:0.1.0": *; expectations-state.final()'
        raw_json = query_typst_raw(typst_file, expr)
        expectations_raw = json.loads(raw_json)
        
        expectations = []
        for exp in expectations_raw:
            # Extract description text from AST
            desc_raw = exp.get("description", {})
            description = extract_text_from_typst_ast(desc_raw)
            
            expectation = Expectation(
                task=int(exp.get("task", 0)),
                part=exp.get("part"),
                group=exp.get("group"),
                description=description,
                points=float(exp.get("points", 0)),
                label=exp.get("label"),
                idx=int(exp.get("idx", 0)),
                order=int(exp.get("order", 0)),
            )
            expectations.append(expectation)
        
        return expectations
    except Exception as exc:
        raise CLIError(f"Failed to query expectations: {exc}") from None


def _get_first_value(row: Dict[str, str], *keys: str) -> str:
    """Returns the first non-empty value for a set of possible CSV headers."""

    for key in keys:
        value = row.get(key, "")
        if value is not None and value.strip():
            return value.strip()
    return ""


def _find_column_single(fieldnames: List[str], desired_name: str) -> Optional[str]:
    """Finds a column using a single name with various matching strategies."""
    if not fieldnames:
        return None
    
    # Normalize the desired name for comparison
    desired_normalized = desired_name.lower().replace(" ", "").replace("_", "").replace(".", "")
    
    # Try exact match first
    if desired_name in fieldnames:
        return desired_name
    
    # Try case-insensitive exact match
    for fname in fieldnames:
        if fname.lower() == desired_name.lower():
            return fname
    
    # Try normalized match (ignoring spaces, underscores, dots and case)
    for fname in fieldnames:
        fname_normalized = fname.lower().replace(" ", "").replace("_", "").replace(".", "")
        if fname_normalized == desired_normalized:
            return fname
    
    return None


def _find_column(fieldnames: List[str], desired_name: str, alternatives: Optional[List[str]] = None) -> Optional[str]:
    """Finds the best matching column name from fieldnames for a desired name.
    
    Tries to match with various strategies:
    1. Exact match
    2. Case-insensitive exact match
    3. Match with underscores/spaces/dots normalized
    4. Alternative names (e.g., "surname" for "last_name")
    
    Returns None if no match is found.
    """
    if not fieldnames:
        return None
    
    # List of alternative names to try for each standard name
    if alternatives is None:
        alternatives = []
    
    # Try the primary name first
    result = _find_column_single(fieldnames, desired_name)
    if result:
        return result
    
    # Try alternative names
    for alt_name in alternatives:
        result = _find_column_single(fieldnames, alt_name)
        if result:
            return result
    
    return None


def select_column_with_fzf(fieldnames: List[str], prompt: str) -> Optional[str]:
    """Uses fzf to let the user select a column from available fieldnames."""
    
    if not fieldnames:
        return None
    
    try:
        process = subprocess.Popen(
            [FZF_CMD, "--prompt", f"{prompt} > ", "--height", "40%", "--reverse"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        stdout, _stderr = process.communicate(input="\n".join(fieldnames))

        if process.returncode != 0:
            return None

        selected = stdout.strip()
        return selected if selected in fieldnames else None
    except FileNotFoundError:
        return None


def detect_csv_delimiter(csv_file: Path) -> str:
    """Detects the delimiter used in a student roster file."""

    with open(csv_file, "r", encoding="utf-8", newline="") as handle:
        sample = handle.read(4096)

    try:
        return csv.Sniffer().sniff(sample, delimiters="\t,;").delimiter
    except csv.Error:
        return CSV_DELIMITER


def load_students(csv_file: Path, interactive: bool = True) -> List[Student]:
    """
    Loads student data from a TSV or CSV file.

    Preferred header format:
        last_name    first_name    class
        Miller       Ava           10A
    
    Column names are matched flexibly (case-insensitive, ignores spaces/underscores/dots).
    If automatic matching fails and interactive=True, the user can select columns via fzf.
    """

    students: List[Student] = []

    try:
        delimiter = detect_csv_delimiter(csv_file)
        with open(csv_file, "r", encoding="utf-8") as handle:
            reader = csv.DictReader(handle, delimiter=delimiter)
            fieldnames = reader.fieldnames or []

            # Find the actual column names using flexible matching
            # Try alternative names for common translations
            last_name_alternatives = ["surname", "lastname", "familyname", "family_name", 
                                       "langname", "nachname", "nom", "apellido", "cognome"]
            first_name_alternatives = ["givenname", "firstname", "given_name", 
                                        "vorname", "prenom", "nombre", "nome"]
            class_alternatives = ["klasse", "classroom", "grade", "year", "course", 
                                   "classe", "curso", "klas", "group", "section"]
            
            last_name_col = _find_column(fieldnames, "last_name", last_name_alternatives)
            first_name_col = _find_column(fieldnames, "first_name", first_name_alternatives)
            class_col = _find_column(fieldnames, "class", class_alternatives)

            # If automatic matching failed, try interactive selection
            if interactive and (not last_name_col or not first_name_col):
                if not last_name_col:
                    last_name_col = select_column_with_fzf(
                        fieldnames, "Select last name column"
                    )
                if not first_name_col:
                    first_name_col = select_column_with_fzf(
                        fieldnames, "Select first name column"
                    )
                if not class_col:
                    class_col = select_column_with_fzf(
                        fieldnames, "Select class column (optional)"
                    )

            if not last_name_col or not first_name_col:
                raise CLIError(
                    "Error: student file must contain 'last_name' and 'first_name' columns. "
                    f"Found: {fieldnames}"
                )

            for row_number, row in enumerate(reader, start=2):
                first_name = _get_first_value(row, first_name_col) if first_name_col else ""
                last_name = _get_first_value(row, last_name_col) if last_name_col else ""
                class_name = _get_first_value(row, class_col) if class_col else ""

                if first_name and last_name:
                    students.append(
                        Student(
                            first_name=first_name,
                            last_name=last_name,
                            class_name=class_name,
                        )
                    )
                elif first_name or last_name:
                    click.echo(
                        "Warning: skipped row "
                        f"{row_number} because the student data is incomplete: "
                        f"first_name='{first_name}', last_name='{last_name}'",
                        err=True,
                    )

    except FileNotFoundError:
        raise CLIError(f"File '{csv_file}' was not found.") from None
    except Exception as exc:
        raise CLIError(f"Error while reading the student file: {exc}") from None

    if not students:
        raise CLIError("No students were found in the student file.")

    return students


def select_with_fzf(patterns: List[str], description: str) -> Path:
    """Uses fzf for interactive file selection."""

    import glob

    files = sorted({match for pattern in patterns for match in glob.glob(pattern)})
    if not files:
        joined_patterns = ", ".join(patterns)
        raise CLIError(f"No {description} files found for patterns '{joined_patterns}'.")

    if len(files) == 1:
        return Path(files[0])

    try:
        process = subprocess.Popen(
            [FZF_CMD, "--prompt", f"Select {description} > ", "--height", "40%", "--reverse"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        stdout, _stderr = process.communicate(input="\n".join(files))

        if process.returncode != 0:
            raise CLIError("Selection cancelled.")

        return Path(stdout.strip())
    except FileNotFoundError:
        raise CLIError(
            f"{FZF_CMD} is not installed. Install it first, for example with: sudo apt install fzf"
        ) from None


# ============================================================================
# ODS creation
# ============================================================================


def create_grade_formula(percent_cell_ref: str, grade_scale: List[GradeLevel]) -> str:
    """Creates an OpenDocument formula for grade calculation."""

    formula = "of:="

    for index, grade_level in enumerate(grade_scale):
        min_decimal = grade_level.min / 100

        if index < len(grade_scale) - 1:
            formula += f'IF({percent_cell_ref}>={min_decimal};"{grade_level.grade}";'
        else:
            formula += f'"{grade_level.grade}"'
            formula += ")" * (len(grade_scale) - 1)

    return formula


def spreadsheet_column_label(index: int) -> str:
    """Converts a 1-based column index to spreadsheet column letters."""

    if index < 1:
        raise ValueError("Spreadsheet columns are 1-based.")

    result = ""
    remaining = index

    while remaining > 0:
        remaining, remainder = divmod(remaining - 1, 26)
        result = chr(65 + remainder) + result

    return result


def spreadsheet_column_index(label: str) -> int:
    """Converts a spreadsheet column label (A, B, ..., AA, AB) to a 1-based index."""
    
    result = 0
    for char in label.upper():
        result = result * 26 + (ord(char) - ord('A') + 1)
    return result


def add_freeze_panes(doc: OpenDocumentSpreadsheet, freeze_rows: int = FREEZE_ROW_COUNT) -> None:
    """Adds freeze-pane configuration to the spreadsheet."""

    config_item_set = ConfigItemSet(name="ooo:view-settings")
    config_item_map_indexed = ConfigItemMapIndexed(name="Views")
    config_item_map_entry = ConfigItemMapEntry()

    config_items = [
        ("HorizontalSplitMode", "short", "0"),
        ("VerticalSplitMode", "short", "2"),
        ("HorizontalSplitPosition", "int", "0"),
        ("VerticalSplitPosition", "int", str(freeze_rows)),
        ("ActiveSplitRange", "short", "2"),
        ("PositionLeft", "int", "0"),
        ("PositionRight", "int", "0"),
        ("PositionTop", "int", "0"),
        ("PositionBottom", "int", str(freeze_rows)),
    ]

    for name, item_type, value in config_items:
        config_item = ConfigItem(name=name, type=item_type)
        config_item.addText(value)
        config_item_map_entry.addElement(config_item)

    config_item_map_indexed.addElement(config_item_map_entry)
    config_item_set.addElement(config_item_map_indexed)
    doc.settings.addElement(config_item_set)


def create_header_rows(table: Table, score_entries: List[ScoreEntry], max_points: float) -> None:
    """Creates the two header rows for the grading sheet."""

    header_row1 = TableRow(stylename="HeaderRowStyle")

    cell = TableCell(stylename="NameHeaderStyle", valuetype="string")
    cell.addElement(P(text="Name"))
    header_row1.addElement(cell)

    for score_entry in score_entries:
        cell = TableCell(stylename="HeaderStyle", valuetype="string")
        cell.addElement(P(text=score_entry.label))
        header_row1.addElement(cell)

    for label in ["Σ", "%", "Grade"]:
        cell = TableCell(stylename="HeaderStyle", valuetype="string")
        cell.addElement(P(text=label))
        header_row1.addElement(cell)

    table.addElement(header_row1)

    header_row2 = TableRow(stylename="HeaderRowStyle")

    cell = TableCell(stylename="NameHeaderStyle", valuetype="string")
    cell.addElement(P(text="Max points"))
    header_row2.addElement(cell)

    for score_entry in score_entries:
        points_str = str(score_entry.points)
        cell = TableCell(stylename="HeaderStyle", valuetype="float", value=points_str)
        cell.addElement(P(text=points_str))
        header_row2.addElement(cell)

    max_points_str = str(max_points)

    cell = TableCell(stylename="HeaderStyle", valuetype="float", value=max_points_str)
    cell.addElement(P(text=max_points_str))
    header_row2.addElement(cell)

    cell = TableCell(stylename="HeaderStyle", valuetype="string")
    cell.addElement(P(text="100"))
    header_row2.addElement(cell)

    cell = TableCell(stylename="HeaderStyle", valuetype="string")
    cell.addElement(P(text=""))
    header_row2.addElement(cell)

    table.addElement(header_row2)


def create_student_row(
    student: Student,
    num_score_entries: int,
    max_points: float,
    grade_scale: List[GradeLevel],
    row_index: int,
) -> TableRow:
    """Creates one spreadsheet row for a student."""

    row = TableRow(stylename="RowStyle")

    cell = TableCell(stylename="CellStyle", valuetype="string")
    cell.addElement(P(text=student.full_name))
    row.addElement(cell)

    for _ in range(num_score_entries):
        cell = TableCell(stylename="CenterStyle", valuetype="float", value="0")
        cell.addElement(P(text=""))
        row.addElement(cell)

    if num_score_entries > 0:
        score_start_col = spreadsheet_column_label(2)
        score_end_col = spreadsheet_column_label(num_score_entries + 1)
        sum_formula = f"of:=SUM([.{score_start_col}{row_index}:.{score_end_col}{row_index}])"
    else:
        sum_formula = "of:=0"

    cell = TableCell(stylename="TotalStyle", valuetype="float", formula=sum_formula)
    cell.addElement(P(text="0"))
    row.addElement(cell)

    sum_col = spreadsheet_column_label(num_score_entries + 2)
    percent_formula = f"of:=[.{sum_col}{row_index}]/{max_points}"
    cell = TableCell(stylename="TotalStyle", valuetype="percentage", formula=percent_formula)
    cell.addElement(P(text="0%"))
    row.addElement(cell)

    percent_col = spreadsheet_column_label(num_score_entries + 3)
    percent_cell = f"[.{percent_col}{row_index}]"
    grade_formula = create_grade_formula(percent_cell, grade_scale)
    cell = TableCell(stylename="GradeStyle", valuetype="string", formula=grade_formula)
    cell.addElement(P(text=""))
    row.addElement(cell)

    return row


def create_ods_grading_sheet(
    score_entries_raw: List[Dict[str, Any]],
    grade_scale_raw: List[Dict[str, Any]],
    students: List[Student],
    output_file: Path,
) -> Dict[str, Any]:
    """Creates an ODS grading sheet for the given assessio document."""

    score_entries = [ScoreEntry(**entry) for entry in score_entries_raw]
    grade_scale = [GradeLevel(**entry) for entry in grade_scale_raw]

    doc = OpenDocumentSpreadsheet()

    style_manager = ODSStyleManager(doc)
    style_manager.create_all_styles()

    table = Table(name="Grading")

    table.addElement(TableColumn(stylename="ColName"))
    for _ in score_entries:
        table.addElement(TableColumn(stylename="ColPoints"))
    table.addElement(TableColumn(stylename="ColTotal"))
    table.addElement(TableColumn(stylename="ColPercent"))
    table.addElement(TableColumn(stylename="ColGrade"))

    max_points = sum(entry.points for entry in score_entries)

    create_header_rows(table, score_entries, max_points)

    start_row = 3
    for index, student in enumerate(students):
        row = create_student_row(
            student=student,
            num_score_entries=len(score_entries),
            max_points=max_points,
            grade_scale=grade_scale,
            row_index=start_row + index,
        )
        table.addElement(row)

    doc.spreadsheet.addElement(table)
    add_freeze_panes(doc)
    doc.save(str(output_file))
    return {
        "output_file": output_file,
        "students": len(students),
        "score_entries": len(score_entries),
        "max_points": max_points,
        "grade_levels": len(grade_scale),
    }


def create_expectation_level_ods_grading_sheet(
    expectations: List[Expectation],
    score_entries_raw: List[Dict[str, Any]],
    grade_scale_raw: List[Dict[str, Any]],
    students: List[Student],
    output_file: Path,
) -> Dict[str, Any]:
    """Creates an ODS grading sheet with individual columns for each expectation."""

    score_entries = [ScoreEntry(**entry) for entry in score_entries_raw]
    grade_scale = [GradeLevel(**entry) for entry in grade_scale_raw]
    
    # Group expectations by their score entry key
    expectations_by_key: Dict[str, List[Expectation]] = {}
    for exp in expectations:
        key = exp.key
        if key not in expectations_by_key:
            expectations_by_key[key] = []
        expectations_by_key[key].append(exp)
    
    # Calculate column widths - we need columns for:
    # - Name
    # - Each expectation
    # - Task totals (one per task)
    # - Overall total
    # - Percentage
    # - Grade
    
    # Get unique task numbers for task total columns
    unique_tasks = sorted(set(exp.task for exp in expectations))
    
    doc = OpenDocumentSpreadsheet()
    style_manager = ODSStyleManager(doc)
    style_manager.create_all_styles()

    table = Table(name="Grading")

    # Add columns: Name, each expectation, each task total, overall total, percent, grade
    table.addElement(TableColumn(stylename="ColName"))
    for exp in expectations:
        table.addElement(TableColumn(stylename="ColPoints"))
    for _ in unique_tasks:
        table.addElement(TableColumn(stylename="ColTotal"))
    table.addElement(TableColumn(stylename="ColTotal"))  # Overall total
    table.addElement(TableColumn(stylename="ColPercent"))
    table.addElement(TableColumn(stylename="ColGrade"))

    max_points = sum(entry.points for entry in score_entries)

    # Create header rows
    header_row1 = TableRow(stylename="HeaderRowStyle")
    
    # Name column
    cell = TableCell(stylename="NameHeaderStyle", valuetype="string")
    cell.addElement(P(text="Name"))
    header_row1.addElement(cell)
    
    # Expectation columns
    for exp in expectations:
        cell = TableCell(stylename="HeaderStyle", valuetype="string")
        # Use a shortened label for the column header
        label = f"{exp.task}{exp.part if exp.part else ''}"
        # Truncate if too long
        if len(label) > 5:
            label = f"T{exp.task}"
        cell.addElement(P(text=label))
        header_row1.addElement(cell)
    
    # Task total columns
    for task in unique_tasks:
        cell = TableCell(stylename="HeaderStyle", valuetype="string")
        cell.addElement(P(text=f"T{task}"))
        header_row1.addElement(cell)
    
    # Overall total, percent, grade
    for label in ["Total", "%", "Grade"]:
        cell = TableCell(stylename="HeaderStyle", valuetype="string")
        cell.addElement(P(text=label))
        header_row1.addElement(cell)
    
    table.addElement(header_row1)
    
    # Second header row with max points
    header_row2 = TableRow(stylename="HeaderRowStyle")
    
    cell = TableCell(stylename="NameHeaderStyle", valuetype="string")
    cell.addElement(P(text="Max points"))
    header_row2.addElement(cell)
    
    # Max points for each expectation
    for exp in expectations:
        cell = TableCell(stylename="HeaderStyle", valuetype="float", value=str(exp.points))
        cell.addElement(P(text=str(exp.points)))
        header_row2.addElement(cell)
    
    # Max points for each task
    task_max_points = {}
    for entry in score_entries:
        task_max_points[entry.key] = entry.points
    
    for task in unique_tasks:
        task_key = str(task)
        max_pts = task_max_points.get(task_key, 0)
        # Also check for subtasks
        for entry in score_entries:
            if str(entry.key).startswith(task_key):
                max_pts += entry.points
        cell = TableCell(stylename="HeaderStyle", valuetype="float", value=str(max_pts))
        cell.addElement(P(text=str(max_pts)))
        header_row2.addElement(cell)
    
    # Overall max points
    cell = TableCell(stylename="HeaderStyle", valuetype="float", value=str(max_points))
    cell.addElement(P(text=str(max_points)))
    header_row2.addElement(cell)
    
    cell = TableCell(stylename="HeaderStyle", valuetype="string")
    cell.addElement(P(text="100"))
    header_row2.addElement(cell)
    
    cell = TableCell(stylename="HeaderStyle", valuetype="string")
    cell.addElement(P(text=""))
    header_row2.addElement(cell)
    
    table.addElement(header_row2)

    # Create student rows
    start_row = 3
    for index, student in enumerate(students):
        row = create_expectation_level_student_row(
            student=student,
            expectations=expectations,
            unique_tasks=unique_tasks,
            score_entries=score_entries,
            max_points=max_points,
            grade_scale=grade_scale,
            row_index=start_row + index,
        )
        table.addElement(row)

    doc.spreadsheet.addElement(table)
    add_freeze_panes(doc)
    doc.save(str(output_file))
    return {
        "output_file": output_file,
        "students": len(students),
        "expectations": len(expectations),
        "max_points": max_points,
        "grade_levels": len(grade_scale),
    }


def create_expectation_level_student_row(
    student: Student,
    expectations: List[Expectation],
    unique_tasks: List[int],
    score_entries: List[ScoreEntry],
    max_points: float,
    grade_scale: List[GradeLevel],
    row_index: int,
) -> TableRow:
    """Creates one spreadsheet row for a student with expectation-level columns."""
    
    row = TableRow(stylename="RowStyle")
    
    # Name cell
    cell = TableCell(stylename="CellStyle", valuetype="string")
    cell.addElement(P(text=student.full_name))
    row.addElement(cell)
    
    # Expectation score cells (empty, to be filled in)
    exp_start_col = 2
    for _ in expectations:
        cell = TableCell(stylename="CenterStyle", valuetype="float", value="0")
        cell.addElement(P(text=""))
        row.addElement(cell)
    
    # Task total cells with formulas
    task_start_col = exp_start_col + len(expectations)
    task_col_map = {task: task_start_col + idx for idx, task in enumerate(unique_tasks)}
    
    for task in unique_tasks:
        # Find all expectation columns for this task
        exp_cols_for_task = []
        for idx, exp in enumerate(expectations):
            if exp.task == task:
                exp_cols_for_task.append(spreadsheet_column_label(exp_start_col + idx))
        
        if exp_cols_for_task:
            start_col = exp_cols_for_task[0]
            end_col = exp_cols_for_task[-1]
            sum_formula = f"of:=SUM([.{start_col}{row_index}:.{end_col}{row_index}])"
        else:
            sum_formula = "of:=0"
        
        cell = TableCell(stylename="TotalStyle", valuetype="float", formula=sum_formula)
        cell.addElement(P(text="0"))
        row.addElement(cell)
    
    # Overall total with formula
    if len(expectations) > 0:
        exp_start = spreadsheet_column_label(exp_start_col)
        exp_end = spreadsheet_column_label(exp_start_col + len(expectations) - 1)
        sum_formula = f"of:=SUM([.{exp_start}{row_index}:.{exp_end}{row_index}])"
    else:
        sum_formula = "of:=0"
    
    total_col = spreadsheet_column_label(task_start_col + len(unique_tasks))
    cell = TableCell(stylename="TotalStyle", valuetype="float", formula=sum_formula)
    cell.addElement(P(text="0"))
    row.addElement(cell)
    
    # Percentage formula
    percent_formula = f"of:=[.{total_col}{row_index}]/{max_points}"
    cell = TableCell(stylename="TotalStyle", valuetype="percentage", formula=percent_formula)
    cell.addElement(P(text="0%"))
    row.addElement(cell)
    
    # Grade formula
    # total_col is something like "B", "AA", etc.
    # We need the next column after total for percent, and after that for grade
    total_col_idx = spreadsheet_column_index(total_col)
    percent_col = spreadsheet_column_label(total_col_idx + 1)
    percent_cell = f"[.{percent_col}{row_index}]"
    grade_formula = create_grade_formula(percent_cell, grade_scale)
    cell = TableCell(stylename="GradeStyle", valuetype="string", formula=grade_formula)
    cell.addElement(P(text=""))
    row.addElement(cell)
    
    return row


# ============================================================================
# ODS parsing
# ============================================================================


def get_row_values(row: odf_table.TableRow) -> List[str]:
    """Extracts cell values from a row, expanding repeated cells."""

    values: List[str] = []
    cells = row.getElementsByType(odf_table.TableCell)

    for cell in cells:
        paragraphs = cell.getElementsByType(odf_text.P)
        cell_value = " ".join(str(paragraph) for paragraph in paragraphs) if paragraphs else ""

        repeat_attr = cell.getAttribute("numbercolumnsrepeated")
        repeat_count = int(repeat_attr) if repeat_attr else 1
        values.extend([cell_value] * repeat_count)

    return values


def parse_ods_students(ods_file: Path) -> List[StudentScore]:
    """Parses student scores from an ODS grading sheet."""

    try:
        doc = opendocument.load(str(ods_file))
    except Exception as exc:
        raise CLIError(f"Error while opening the ODS file: {exc}") from None

    sheets = doc.spreadsheet.getElementsByType(odf_table.Table)
    if not sheets:
        raise CLIError("No table was found in the ODS file.")

    sheet = sheets[0]
    rows = sheet.getElementsByType(odf_table.TableRow)
    if len(rows) < 3:
        raise CLIError("ODS file has too few rows; expected at least 3.")

    column_names = get_row_values(rows[0])

    score_col_end = len(column_names)
    for index, column_name in enumerate(column_names):
        if column_name in ["Σ", "%", "Grade", "Note", "Total"]:
            score_col_end = index
            break

    grade_col_index = None
    for candidate in ["Grade", "Note"]:
        try:
            grade_col_index = column_names.index(candidate)
            break
        except ValueError:
            continue

    students_data: List[StudentScore] = []
    for row in rows[2:]:
        row_values = get_row_values(row)
        if not row_values or not row_values[0].strip():
            continue

        name = row_values[0].strip()
        scores: Dict[str, str] = {}

        for index in range(1, min(score_col_end, len(row_values))):
            column_name = column_names[index]
            if not column_name:
                continue
            scores[column_name] = row_values[index].strip()

        grade = None
        if grade_col_index is not None and grade_col_index < len(row_values):
            grade = row_values[grade_col_index].strip() or None

        students_data.append(StudentScore(name=name, scores=scores, grade=grade))

    if not students_data:
        raise CLIError("No students were found in the ODS file.")

    return students_data


def parse_ods_students_expectations(
    ods_file: Path, typst_file: Path
) -> List[StudentScore]:
    """Parses student scores from an expectation-level ODS grading sheet."""
    
    try:
        doc = opendocument.load(str(ods_file))
    except Exception as exc:
        raise CLIError(f"Error while opening the ODS file: {exc}") from None

    sheets = doc.spreadsheet.getElementsByType(odf_table.Table)
    if not sheets:
        raise CLIError("No table was found in the ODS file.")

    sheet = sheets[0]
    rows = sheet.getElementsByType(odf_table.TableRow)
    if len(rows) < 3:
        raise CLIError("ODS file has too few rows; expected at least 3.")

    # Get column names from first header row
    column_names = get_row_values(rows[0])
    
    # Query the expectations from the Typst file to get the correct keys
    try:
        expectations = query_all_expectations(typst_file)
        score_entries = query_typst(typst_file, QUERY_SCORE_ENTRIES_LABEL)
    except Exception as exc:
        raise CLIError(f"Failed to query Typst document for expectation keys: {exc}") from None
    
    # Build the mapping from column index to expectation key
    # The first column is Name, then each expectation, then task totals, then Total, %, Grade
    # We need to identify which columns correspond to which expectations
    
    # Column 0 is always Name
    # Columns 1 to N are expectations
    # Then task totals, then Total, %, Grade
    
    # Find the grade column index
    grade_col_index = None
    for candidate in ["Grade", "Note"]:
        try:
            grade_col_index = column_names.index(candidate)
            break
        except ValueError:
            continue
    
    # Find the total column index (overall total)
    total_col_index = None
    for candidate in ["Total", "Σ"]:
        try:
            total_col_index = column_names.index(candidate)
            break
        except ValueError:
            continue
    
    # Find the percent column index
    percent_col_index = None
    for candidate in ["%", "Percent"]:
        try:
            percent_col_index = column_names.index(candidate)
            break
        except ValueError:
            continue
    
    # The expectation columns are between Name (0) and the first non-expectation column
    # We need to determine which columns are expectations vs task totals
    # We'll assume that columns after Name up to (but not including) the task total/Total columns are expectations
    
    # For simplicity, let's assume the format is:
    # [Name, Exp1, Exp2, ..., ExpN, Task1_Total, Task2_Total, ..., Total, %, Grade]
    # We need to identify which columns are task totals by their header (T1, T2, etc.)
    
    # Find where task totals start
    task_total_start = None
    for idx, name in enumerate(column_names[1:], start=1):
        if name and (name.startswith("T") or name in ["Total", "Σ", "%", "Grade", "Note"]):
            task_total_start = idx
            break
    
    # If we couldn't find task totals, assume all columns after Name except Total/%/Grade are expectations
    if task_total_start is None:
        # Find the first special column
        for idx, name in enumerate(column_names[1:], start=1):
            if name in ["Total", "Σ", "%", "Grade", "Note"]:
                task_total_start = idx
                break
    
    if task_total_start is None:
        task_total_start = len(column_names)
    
    # Now build the expectation keys
    # For expectation columns, we use the order from the Typst file
    # The first expectation column (index 1) corresponds to the first expectation, etc.
    
    students_data: List[StudentScore] = []
    for row in rows[2:]:
        row_values = get_row_values(row)
        if not row_values or not row_values[0].strip():
            continue

        name = row_values[0].strip()
        scores: Dict[str, str] = {}
        
        # Add expectation scores
        for idx in range(1, min(task_total_start, len(row_values))):
            if idx - 1 < len(expectations):
                exp = expectations[idx - 1]
                scores[exp.key] = row_values[idx].strip()
        
        # Add task totals if present
        # Find all task total columns (they have headers like T1, T2, etc.)
        for idx, col_name in enumerate(column_names):
            if col_name and col_name.startswith("T") and col_name[1:].isdigit():
                task_num = int(col_name[1:])
                if idx < len(row_values):
                    scores[f"task_{task_num}_total"] = row_values[idx].strip()
        
        # Add overall total
        if total_col_index is not None and total_col_index < len(row_values):
            scores["total"] = row_values[total_col_index].strip()
        
        # Add grade
        grade = None
        if grade_col_index is not None and grade_col_index < len(row_values):
            grade = row_values[grade_col_index].strip() or None
        
        students_data.append(StudentScore(name=name, scores=scores, grade=grade))
    
    if not students_data:
        raise CLIError("No students were found in the ODS file.")
    
    return students_data


# ============================================================================
# Applying scores back to Typst
# ============================================================================


def create_temp_students_tsv(students_data: List[StudentScore], base_dir: Path) -> Path:
    """Creates a temporary TSV file with student names."""

    temp_csv_path = base_dir / ".students_tmp.tsv"

    with open(temp_csv_path, "w", encoding="utf-8") as handle:
        handle.write("last_name\tfirst_name\tclass\n")
        for student_score in students_data:
            if "," in student_score.name:
                parts = student_score.name.split(",", 1)
                last_name = parts[0].strip()
                first_name = parts[1].strip()
            else:
                last_name = student_score.name.strip()
                first_name = ""
            handle.write(f"{last_name}\t{first_name}\t\n")

    return temp_csv_path


def create_temp_scores_json(students_data: List[StudentScore], base_dir: Path) -> Path:
    """Creates a temporary JSON file with student scores."""

    temp_scores_path = base_dir / ".scores_tmp.json"

    scores_dict: Dict[str, Dict[str, Any]] = {}
    for student in students_data:
        student_data: Dict[str, Any] = dict(student.scores)
        if student.grade:
            student_data["grade"] = student.grade
        scores_dict[student.name] = student_data

    with open(temp_scores_path, "w", encoding="utf-8") as handle:
        json.dump(scores_dict, handle, ensure_ascii=False, indent=2)

    return temp_scores_path


def _format_typst_number(value: float) -> str:
    """Formats a number as a Typst literal."""

    if float(value).is_integer():
        return str(int(value))
    return format(value, ".15g")


def to_typst_literal(value: Any) -> str:
    """Converts a Python value to a Typst literal."""

    if value is None:
        return "none"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return _format_typst_number(float(value))
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (list, tuple)):
        items = ", ".join(to_typst_literal(item) for item in value)
        if len(value) == 1:
            items += ","
        return f"({items})"
    if isinstance(value, dict):
        items = ", ".join(f"{key}: {to_typst_literal(item)}" for key, item in value.items())
        return f"({items})"
    raise TypeError(f"Unsupported Typst literal value: {type(value)!r}")


def find_assessio_import_target(content: str) -> str:
    """Finds the import target used for the assessio package in a Typst file."""

    for line in content.splitlines():
        match = re.match(r'\s*#import\s+("([^"]+)"|@\S+?)\s*:', line)
        if not match:
            continue

        target = match.group(1)
        normalized_target = match.group(2) or target
        if "assessio" in normalized_target or normalized_target.endswith("lib.typ"):
            return target

    raise ValueError("Could not find an assessio import in the Typst file.")


def extract_document_language(content: str) -> str:
    """Extracts the language setting from a Typst document."""

    match = re.search(r'#set text\([^)]*lang:\s*["\']([^"\']+)["\']', content)
    if match:
        return match.group(1)
    
    return "en"  # Default to English


def create_apply_wrapper(
    assessio_import_target: str,
    typst_file: Path,
    students_tsv: Path,
    scores_path: Path,
    wrapper_path: Path,
    grade_config: Dict[str, Any],
    document_lang: str = "en",
) -> None:
    """Creates a temporary wrapper that suppresses master renders and appends batch rubrics."""

    # Use paths relative to assessio package directory
    # Since the files are now in the assessio package dir, we can use just the filename
    students_arg = students_tsv.name
    scores_arg = scores_path.name

    wrapper_lines = [
        f"#import {assessio_import_target}: generate-with-all-rubrics",
        "",
        f"#set text(lang: {to_typst_literal(document_lang)})",
        "",
        "#generate-with-all-rubrics(",
        f"  {to_typst_literal(students_arg)},",
        "  {",
        f"    include {to_typst_literal(typst_file.name)}",
        "  },",
        f'  grading-system: {to_typst_literal(grade_config.get("grading_system", "grades"))},',
    ]

    if grade_config.get("scale") is not None:
        wrapper_lines.append(f"  scale: {to_typst_literal(grade_config['scale'])},")

    wrapper_lines.extend(
        [
            f"  scores-file: {to_typst_literal(scores_arg)},",
            ")",
            "",
        ]
    )

    with open(wrapper_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(wrapper_lines))


def cleanup_temp_files(*file_paths: Path) -> None:
    """Removes temporary files if they exist."""

    for file_path in file_paths:
        try:
            if file_path.exists():
                file_path.unlink()
        except Exception as exc:
            click.echo(f"Warning: could not remove temporary file {file_path}: {exc}", err=True)


def default_generate_output(typst_path: Path) -> Path:
    """Returns the default grading-sheet output path for a Typst file."""

    return typst_path.with_name(f"{typst_path.stem}_grading.ods")


def default_apply_output(typst_path: Path) -> Path:
    """Returns the default PDF output path for a Typst file."""

    return typst_path.with_name(f"{typst_path.stem}_all.pdf")


def generate_grading_sheet(typst_path: Path, csv_path: Path, output_path: Path) -> Dict[str, Any]:
    """Generates an ODS grading sheet for one assessio document."""

    score_entries = query_typst(typst_path, QUERY_SCORE_ENTRIES_LABEL)
    grade_scale = query_typst(typst_path, QUERY_GRADE_SCALE_LABEL)
    students = load_students(csv_path)
    summary = create_ods_grading_sheet(score_entries, grade_scale, students, output_path)
    summary["typst_file"] = typst_path
    summary["students_file"] = csv_path
    return summary


def generate_grading_sheet_expectations(typst_path: Path, csv_path: Path, output_path: Path) -> Dict[str, Any]:
    """Generates an ODS grading sheet with individual columns for each expectation."""

    score_entries = query_typst(typst_path, QUERY_SCORE_ENTRIES_LABEL)
    grade_scale = query_typst(typst_path, QUERY_GRADE_SCALE_LABEL)
    expectations = query_all_expectations(typst_path)
    students = load_students(csv_path)
    summary = create_expectation_level_ods_grading_sheet(
        expectations, score_entries, grade_scale, students, output_path
    )
    summary["typst_file"] = typst_path
    summary["students_file"] = csv_path
    return summary


def apply_grading_sheet(typst_path: Path, ods_path: Path, output_path: Path) -> Dict[str, Any]:
    """Applies an ODS grading sheet and builds the combined rubric PDF."""

    temp_csv_path: Optional[Path] = None
    temp_scores_path: Optional[Path] = None
    temp_typst_path: Optional[Path] = None

    try:
        # Try to detect if this is an expectation-level ODS by checking the number of columns
        # If it has more columns than just score entries + 3 (Total, %, Grade), it's expectation-level
        try:
            doc = opendocument.load(str(ods_path))
            sheets = doc.spreadsheet.getElementsByType(odf_table.Table)
            if sheets:
                rows = sheets[0].getElementsByType(odf_table.TableRow)
                if len(rows) >= 1:
                    header_cells = rows[0].getElementsByType(odf_table.TableCell)
                    num_columns = len(header_cells)
                    # Query the expected number of columns for task-level
                    score_entries = query_typst(typst_path, QUERY_SCORE_ENTRIES_LABEL)
                    expected_task_level_columns = len(score_entries) + 4  # Name + score entries + Total + % + Grade
                    
                    if num_columns > expected_task_level_columns + 5:  # Allow some margin
                        # This is likely an expectation-level ODS
                        students_data = parse_ods_students_expectations(ods_path, typst_path)
                    else:
                        # This is a task-level ODS
                        students_data = parse_ods_students(ods_path)
                else:
                    students_data = parse_ods_students(ods_path)
            else:
                students_data = parse_ods_students(ods_path)
        except Exception:
            # If detection fails, fall back to task-level parsing
            students_data = parse_ods_students(ods_path)
        
        typst_dir = typst_path.parent
        grade_config = query_typst(typst_path, QUERY_GRADE_CONFIG_LABEL)
        
        # Get the assessio package directory
        assessio_pkg_dir = Path("~/.local/share/typst/packages/local/assessio/0.1.0").expanduser().resolve()
        
        # Create temporary files in the assessio package directory
        temp_csv_path = create_temp_students_tsv(students_data, assessio_pkg_dir)
        temp_scores_path = create_temp_scores_json(students_data, assessio_pkg_dir)

        with open(typst_path, "r", encoding="utf-8") as handle:
            typst_content = handle.read()

        assessio_import_target = find_assessio_import_target(typst_content)
        document_lang = extract_document_language(typst_content)
        temp_typst_path = typst_dir / f".{typst_path.stem}_tmp.typ"
        create_apply_wrapper(
            assessio_import_target,
            typst_path,
            temp_csv_path,
            temp_scores_path,
            temp_typst_path,
            grade_config,
            document_lang,
        )

        root = project_root(typst_path)
        compile_cmd = [
            TYPST_CMD,
            "compile",
            "--root",
            str(root),
            str(temp_typst_path.resolve()),
            str(output_path),
        ]
        run_command(compile_cmd, "Compilation failed")

        return {
            "output_file": output_path,
            "rubrics": len(students_data),
            "typst_file": typst_path,
            "grading_file": ods_path,
        }
    finally:
        cleanup_temp_files(
            *(path for path in [temp_csv_path, temp_scores_path, temp_typst_path] if path is not None)
        )


def format_cli_error(exc: Exception) -> str:
    """Formats a user-facing error message."""

    return str(exc)


def launch_gui() -> None:
    """Launches the desktop GUI."""

    if os.environ.get(GUI_TEST_ENV) == "1":
        print(GUI_TEST_MARKER)
        return

    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
    except Exception as exc:
        raise CLIError(f"Failed to load the GUI toolkit: {exc}") from None

    class AssessioGUI:
        def __init__(self, root: Any) -> None:
            self.root = root
            self.root.title("assessio")
            self.root.minsize(760, 420)
            self.busy = False
            self.run_buttons: List[Any] = []

            self.generate_typst = tk.StringVar()
            self.generate_students = tk.StringVar()
            self.generate_output = tk.StringVar()
            self.apply_typst = tk.StringVar()
            self.apply_ods = tk.StringVar()
            self.apply_output = tk.StringVar()

            container = ttk.Frame(root, padding=16)
            container.grid(sticky="nsew")
            root.columnconfigure(0, weight=1)
            root.rowconfigure(0, weight=1)
            container.columnconfigure(0, weight=1)
            container.rowconfigure(1, weight=1)

            ttk.Label(
                container,
                text="Create grading sheets or compile student rubric PDFs.",
            ).grid(row=0, column=0, sticky="w", pady=(0, 12))

            notebook = ttk.Notebook(container)
            notebook.grid(row=1, column=0, sticky="nsew")

            self._build_generate_tab(notebook, tk, ttk, filedialog)
            self._build_apply_tab(notebook, tk, ttk, filedialog)

            status_frame = ttk.LabelFrame(container, text="Status", padding=8)
            status_frame.grid(row=2, column=0, sticky="nsew", pady=(12, 0))
            status_frame.columnconfigure(0, weight=1)
            status_frame.rowconfigure(0, weight=1)

            self.status_text = tk.Text(status_frame, height=8, wrap="word", state="disabled")
            self.status_text.grid(row=0, column=0, sticky="nsew")
            scrollbar = ttk.Scrollbar(status_frame, command=self.status_text.yview)
            scrollbar.grid(row=0, column=1, sticky="ns")
            self.status_text.configure(yscrollcommand=scrollbar.set)
            self._append_status("GUI ready.")

        def _build_generate_tab(self, notebook: Any, tk_mod: Any, ttk_mod: Any, filedialog_mod: Any) -> None:
            frame = ttk_mod.Frame(notebook, padding=12)
            frame.columnconfigure(1, weight=1)
            notebook.add(frame, text="Generate ODS")

            self._path_row(
                frame,
                ttk_mod,
                0,
                "Typst file",
                self.generate_typst,
                lambda: self._choose_open_file(
                    self.generate_typst,
                    filedialog_mod,
                    title="Choose assessio Typst file",
                    filetypes=[("Typst files", "*.typ"), ("All files", "*")],
                ),
            )
            self._path_row(
                frame,
                ttk_mod,
                1,
                "Student roster",
                self.generate_students,
                lambda: self._choose_open_file(
                    self.generate_students,
                    filedialog_mod,
                    title="Choose student roster",
                    filetypes=[("Roster files", "*.tsv *.csv"), ("All files", "*")],
                ),
            )
            self._path_row(
                frame,
                ttk_mod,
                2,
                "Output ODS",
                self.generate_output,
                lambda: self._choose_save_file(
                    self.generate_output,
                    filedialog_mod,
                    title="Save grading sheet as",
                    defaultextension=".ods",
                    filetypes=[("ODS files", "*.ods"), ("All files", "*")],
                ),
            )

            ttk_mod.Label(
                frame,
                text="Leave the output path empty to use the default <typst-file>_grading.ods.",
            ).grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 12))

            button = ttk_mod.Button(frame, text="Generate grading sheet", command=self._submit_generate)
            button.grid(row=4, column=0, sticky="w")
            self.run_buttons.append(button)

        def _build_apply_tab(self, notebook: Any, tk_mod: Any, ttk_mod: Any, filedialog_mod: Any) -> None:
            frame = ttk_mod.Frame(notebook, padding=12)
            frame.columnconfigure(1, weight=1)
            notebook.add(frame, text="Compile PDFs")

            self._path_row(
                frame,
                ttk_mod,
                0,
                "Typst file",
                self.apply_typst,
                lambda: self._choose_open_file(
                    self.apply_typst,
                    filedialog_mod,
                    title="Choose assessio Typst file",
                    filetypes=[("Typst files", "*.typ"), ("All files", "*")],
                ),
            )
            self._path_row(
                frame,
                ttk_mod,
                1,
                "Grading ODS",
                self.apply_ods,
                lambda: self._choose_open_file(
                    self.apply_ods,
                    filedialog_mod,
                    title="Choose grading sheet",
                    filetypes=[("ODS files", "*.ods"), ("All files", "*")],
                ),
            )
            self._path_row(
                frame,
                ttk_mod,
                2,
                "Output PDF",
                self.apply_output,
                lambda: self._choose_save_file(
                    self.apply_output,
                    filedialog_mod,
                    title="Save rubric PDF as",
                    default_extension=".pdf",
                    filetypes=[("PDF files", "*.pdf"), ("All files", "*")],
                ),
            )

            ttk_mod.Label(
                frame,
                text="Leave the output path empty to use the default <typst-file>_all.pdf.",
            ).grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 12))

            button = ttk_mod.Button(frame, text="Compile rubric PDF", command=self._submit_apply)
            button.grid(row=4, column=0, sticky="w")
            self.run_buttons.append(button)

        def _path_row(
            self,
            frame: Any,
            ttk_mod: Any,
            row: int,
            label: str,
            variable: Any,
            browse_command: Callable[[], None],
        ) -> None:
            ttk_mod.Label(frame, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=4)
            ttk_mod.Entry(frame, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=4)
            ttk_mod.Button(frame, text="Browse…", command=browse_command).grid(
                row=row, column=2, sticky="w", padx=(8, 0), pady=4
            )

        def _choose_open_file(self, variable: Any, filedialog_mod: Any, **kwargs: Any) -> None:
            path = filedialog_mod.askopenfilename(**kwargs)
            if path:
                variable.set(path)

        def _choose_save_file(self, variable: Any, filedialog_mod: Any, **kwargs: Any) -> None:
            path = filedialog_mod.asksaveasfilename(**kwargs)
            if path:
                variable.set(path)

        def _resolve_input_path(self, value: str, label: str) -> Path:
            if not value.strip():
                raise CLIError(f"Missing {label}.")
            return Path(value).expanduser().resolve()

        def _resolve_optional_output(self, value: str, default_factory: Callable[[], Path]) -> Path:
            if value.strip():
                return Path(value).expanduser().resolve()
            return default_factory()

        def _set_busy(self, busy: bool) -> None:
            self.busy = busy
            state = "disabled" if busy else "normal"
            for button in self.run_buttons:
                button.configure(state=state)

        def _append_status(self, message: str) -> None:
            self.status_text.configure(state="normal")
            self.status_text.insert("end", message.rstrip() + "\n")
            self.status_text.see("end")
            self.status_text.configure(state="disabled")

        def _run_task(self, action: str, task: Callable[[], Dict[str, Any]], success_message: Callable[[Dict[str, Any]], str]) -> None:
            if self.busy:
                return

            self._set_busy(True)
            self._append_status(f"{action}...")

            def worker() -> None:
                try:
                    result = task()
                except Exception as exc:
                    message = format_cli_error(exc)
                    self.root.after(0, lambda: self._finish_error(action, message, messagebox))
                else:
                    self.root.after(0, lambda: self._finish_success(action, success_message(result), messagebox))

            threading.Thread(target=worker, daemon=True).start()

        def _finish_success(self, action: str, message: str, messagebox_mod: Any) -> None:
            self._set_busy(False)
            self._append_status(message)
            messagebox_mod.showinfo("assessio", message)

        def _finish_error(self, action: str, message: str, messagebox_mod: Any) -> None:
            self._set_busy(False)
            self._append_status(f"{action} failed: {message}")
            messagebox_mod.showerror("assessio", message)

        def _submit_generate(self) -> None:
            try:
                typst_path = self._resolve_input_path(self.generate_typst.get(), "Typst file")
                csv_path = self._resolve_input_path(self.generate_students.get(), "student roster")
                output_path = self._resolve_optional_output(
                    self.generate_output.get(), lambda: default_generate_output(typst_path)
                )
            except Exception as exc:
                messagebox.showerror("assessio", format_cli_error(exc))
                return

            self._run_task(
                "Generating grading sheet",
                lambda: generate_grading_sheet(typst_path, csv_path, output_path),
                lambda summary: (
                    f"Created ODS grading sheet: {summary['output_file']}\n"
                    f"- {summary['students']} students\n"
                    f"- {summary['score_entries']} score columns\n"
                    f"- {summary['max_points']} maximum points"
                ),
            )

        def _submit_apply(self) -> None:
            try:
                typst_path = self._resolve_input_path(self.apply_typst.get(), "Typst file")
                ods_path = self._resolve_input_path(self.apply_ods.get(), "grading ODS file")
                output_path = self._resolve_optional_output(
                    self.apply_output.get(), lambda: default_apply_output(typst_path)
                )
            except Exception as exc:
                messagebox.showerror("assessio", format_cli_error(exc))
                return

            self._run_task(
                "Compiling rubric PDF",
                lambda: apply_grading_sheet(typst_path, ods_path, output_path),
                lambda summary: (
                    f"Created PDF: {summary['output_file']}\n"
                    f"- {summary['rubrics']} rubrics generated"
                ),
            )

    try:
        root = tk.Tk()
    except Exception as exc:
        raise CLIError(
            "GUI mode requires a graphical environment. Use CLI commands such as 'generate' or 'apply' in headless environments."
        ) from exc

    AssessioGUI(root)
    root.mainloop()


# ============================================================================
# CLI commands
# ============================================================================


@click.group()
@click.version_option(version="2.1.0")
@click.option("--debug/--no-debug", default=False, hidden=True)
@click.pass_context
def cli(ctx: click.Context, debug: bool) -> None:
    """
    assessio CLI - Convenience commands for assessio documents.

    Commands:
    - gui: open the desktop GUI
    - generate: build an ODS grading sheet from a Typst file
    - apply: compile a PDF with all student-specific rubrics
    """

    ctx.ensure_object(dict)
    ctx.obj["debug"] = debug


@cli.command()
def gui() -> None:
    """Open the desktop GUI."""

    try:
        launch_gui()
    except Exception as exc:
        click.echo(f"Error: {format_cli_error(exc)}", err=True)
        if debug_enabled():
            click.echo(traceback.format_exc(), err=True)
        sys.exit(1)


@cli.command()
@click.argument("typst-file", type=click.Path(exists=True), required=False)
@click.argument("students-csv", type=click.Path(exists=True), required=False)
@click.option(
    "-o",
    "--output",
    type=click.Path(),
    help="Output ODS file (default: <typst-file>_grading.ods)",
)
@click.option(
    "-e",
    "--expectations",
    is_flag=True,
    default=False,
    help="Create columns for each individual expectation instead of task-level aggregates",
)
def generate(typst_file: Optional[str], students_csv: Optional[str], output: Optional[str], expectations: bool) -> None:
    """
    Generate an ODS grading sheet from an assessio Typst document.

    If no files are passed, fzf is used for interactive selection.
    Use --expectations to create columns for each individual expectation.
    """

    typst_path = (
        Path(typst_file).resolve()
        if typst_file
        else select_with_fzf(["*.typ"], "Typst").resolve()
    )
    csv_path = (
        Path(students_csv).resolve()
        if students_csv
        else select_with_fzf(["*.tsv", "*.csv"], "student roster").resolve()
    )

    output_path = Path(output).resolve() if output else default_generate_output(typst_path)

    try:
        if expectations:
            summary = generate_grading_sheet_expectations(typst_path, csv_path, output_path)
            click.echo(f"Created ODS grading sheet: {summary['output_file']}")
            click.echo(f"  - {summary['students']} students")
            click.echo(f"  - {summary['expectations']} expectation columns")
            click.echo(f"  - {summary['max_points']} maximum points")
        else:
            summary = generate_grading_sheet(typst_path, csv_path, output_path)
            click.echo(f"Created ODS grading sheet: {summary['output_file']}")
            click.echo(f"  - {summary['students']} students")
            click.echo(f"  - {summary['score_entries']} score columns")
            click.echo(f"  - {summary['max_points']} maximum points")

    except Exception as exc:
        click.echo(f"Error: {format_cli_error(exc)}", err=True)
        if debug_enabled():
            click.echo(traceback.format_exc(), err=True)
        sys.exit(1)


@cli.command()
@click.argument("typst-file", type=click.Path(exists=True), required=False)
@click.argument("grading-ods", type=click.Path(exists=True), required=False)
@click.option(
    "-o",
    "--output",
    type=click.Path(),
    help="Output PDF file (default: <typst-file-basename>_all.pdf)",
)
@click.option(
    "-e",
    "--expectations",
    is_flag=True,
    default=False,
    help="Parse an expectation-level ODS file (with individual expectation columns)",
)
def apply(typst_file: Optional[str], grading_ods: Optional[str], output: Optional[str], expectations: bool) -> None:
    """
    Apply an ODS grading sheet and compile all student-specific rubrics.

    The command reads the spreadsheet, creates temporary student and score files,
    builds a small wrapper document around the original Typst source, and
    compiles the final PDF.
    Use --expectations if the ODS has individual expectation columns.
    """

    typst_path = (
        Path(typst_file).resolve()
        if typst_file
        else select_with_fzf(["*.typ"], "Typst").resolve()
    )
    ods_path = (
        Path(grading_ods).resolve()
        if grading_ods
        else select_with_fzf(["*.ods"], "ODS").resolve()
    )

    output_path = Path(output).resolve() if output else default_apply_output(typst_path)

    try:
        if expectations:
            # Force expectation-level parsing
            students_data = parse_ods_students_expectations(ods_path, typst_path)
            grade_config = query_typst(typst_path, QUERY_GRADE_CONFIG_LABEL)
            
            # Get the assessio package directory
            assessio_pkg_dir = Path("~/.local/share/typst/packages/local/assessio/0.1.0").expanduser().resolve()
            
            # Create temporary files in the assessio package directory
            temp_csv_path = create_temp_students_tsv(students_data, assessio_pkg_dir)
            temp_scores_path = create_temp_scores_json(students_data, assessio_pkg_dir)
            
            with open(typst_path, "r", encoding="utf-8") as handle:
                typst_content = handle.read()
            
            assessio_import_target = find_assessio_import_target(typst_content)
            document_lang = extract_document_language(typst_content)
            temp_typst_path = typst_path.parent / f".{typst_path.stem}_tmp.typ"
            create_apply_wrapper(
                assessio_import_target,
                typst_path,
                temp_csv_path,
                temp_scores_path,
                temp_typst_path,
                grade_config,
                document_lang,
            )
            
            root = project_root(typst_path)
            compile_cmd = [
                TYPST_CMD,
                "compile",
                "--root",
                str(root),
                str(temp_typst_path.resolve()),
                str(output_path),
            ]
            run_command(compile_cmd, "Compilation failed")
            
            summary = {
                "output_file": output_path,
                "rubrics": len(students_data),
                "typst_file": typst_path,
                "grading_file": ods_path,
            }
        else:
            summary = apply_grading_sheet(typst_path, ods_path, output_path)
        click.echo(f"Created PDF: {summary['output_file']}")
        click.echo(f"  - {summary['rubrics']} rubrics generated")

    except Exception as exc:
        click.echo(f"Error: {format_cli_error(exc)}", err=True)
        if debug_enabled():
            click.echo(traceback.format_exc(), err=True)
        sys.exit(1)


def main() -> None:
    args = sys.argv[1:]

    if not args:
        try:
            launch_gui()
        except Exception as exc:
            click.echo(f"Error: {format_cli_error(exc)}", err=True)
            if debug_enabled():
                click.echo(traceback.format_exc(), err=True)
            sys.exit(1)
        return

    cli.main(args=args, prog_name="assessio", obj={}, standalone_mode=True)


if __name__ == "__main__":
    main()
