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


def _get_first_value(row: Dict[str, str], *keys: str) -> str:
    """Returns the first non-empty value for a set of possible CSV headers."""

    for key in keys:
        value = row.get(key, "")
        if value is not None and value.strip():
            return value.strip()
    return ""


def detect_csv_delimiter(csv_file: Path) -> str:
    """Detects the delimiter used in a student roster file."""

    with open(csv_file, "r", encoding="utf-8", newline="") as handle:
        sample = handle.read(4096)

    try:
        return csv.Sniffer().sniff(sample, delimiters="\t,;").delimiter
    except csv.Error:
        return CSV_DELIMITER


def load_students(csv_file: Path) -> List[Student]:
    """
    Loads student data from a TSV or CSV file.

    Preferred header format:
        last_name    first_name    class
        Miller       Ava           10A
    """

    students: List[Student] = []

    try:
        delimiter = detect_csv_delimiter(csv_file)
        with open(csv_file, "r", encoding="utf-8") as handle:
            reader = csv.DictReader(handle, delimiter=delimiter)
            fieldnames = reader.fieldnames or []

            required_fields = {"last_name", "first_name"}
            if not required_fields.issubset(fieldnames):
                raise CLIError(
                    "Error: student file must contain 'last_name' and 'first_name'. "
                    f"Found: {fieldnames}"
                )

            for row_number, row in enumerate(reader, start=2):
                first_name = _get_first_value(row, "first_name")
                last_name = _get_first_value(row, "last_name")
                class_name = _get_first_value(row, "class")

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


def create_apply_wrapper(
    assessio_import_target: str,
    typst_file: Path,
    students_tsv: Path,
    scores_path: Path,
    wrapper_path: Path,
    grade_config: Dict[str, Any],
) -> None:
    """Creates a temporary wrapper that suppresses master renders and appends batch rubrics."""

    root = project_root(typst_file)
    students_arg = students_tsv.resolve().relative_to(root.resolve()).as_posix()
    scores_arg = scores_path.resolve().relative_to(root.resolve()).as_posix()

    wrapper_lines = [
        f"#import {assessio_import_target}: generate-rubrics-from-state",
        '#let _assessio_render_suppressed = state("_assessio-render-suppressed", false)',
        "#_assessio_render_suppressed.update(_ => true)",
        "",
        f"#include {to_typst_literal(typst_file.name)}",
        "",
        "#_assessio_render_suppressed.update(_ => false)",
        "",
        "#generate-rubrics-from-state(",
        f"  {to_typst_literal(students_arg)},",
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


def apply_grading_sheet(typst_path: Path, ods_path: Path, output_path: Path) -> Dict[str, Any]:
    """Applies an ODS grading sheet and builds the combined rubric PDF."""

    temp_csv_path: Optional[Path] = None
    temp_scores_path: Optional[Path] = None
    temp_typst_path: Optional[Path] = None

    try:
        students_data = parse_ods_students(ods_path)
        typst_dir = typst_path.parent
        grade_config = query_typst(typst_path, QUERY_GRADE_CONFIG_LABEL)
        temp_csv_path = create_temp_students_tsv(students_data, typst_dir)
        temp_scores_path = create_temp_scores_json(students_data, typst_dir)

        with open(typst_path, "r", encoding="utf-8") as handle:
            typst_content = handle.read()

        assessio_import_target = find_assessio_import_target(typst_content)
        temp_typst_path = typst_dir / f".{typst_path.stem}_tmp.typ"
        create_apply_wrapper(
            assessio_import_target,
            typst_path,
            temp_csv_path,
            temp_scores_path,
            temp_typst_path,
            grade_config,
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
def generate(typst_file: Optional[str], students_csv: Optional[str], output: Optional[str]) -> None:
    """
    Generate an ODS grading sheet from an assessio Typst document.

    If no files are passed, fzf is used for interactive selection.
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
def apply(typst_file: Optional[str], grading_ods: Optional[str], output: Optional[str]) -> None:
    """
    Apply an ODS grading sheet and compile all student-specific rubrics.

    The command reads the spreadsheet, creates temporary student and score files,
    builds a small wrapper document around the original Typst source, and
    compiles the final PDF.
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
