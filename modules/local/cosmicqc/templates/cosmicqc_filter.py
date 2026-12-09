#!/usr/bin/env python3
"""
Nextflow template script to apply coSMicQC outlier detection to a per-plate parquet file.
Filter conditions and z-score thresholds are loaded from a JSON settings file.
Cells failing any condition are removed; outputs include a filtered parquet,
a compressed CSV of outlier indices, and a JSON summary of settings and results.
"""

import json
import math
import re
import sys
from importlib.metadata import version

import cosmicqc
import pandas as pd

# Standard cell-identifier columns; plate/well/site identify the image,
# ImageNumber + ObjectNumber uniquely identify the cell within it.
REQUIRED_METADATA = [
    "Metadata_Plate",
    "Metadata_Well",
    "Metadata_ImageNumber",
    "Metadata_ObjectNumber",
]

OPTIONAL_METADATA = [
    "Image_Metadata_Site",
    "Cells_Number_Object_Number",
    "Nuclei_Number_Object_Number",
    "Cytoplasm_Number_Object_Number",
]

# Standard microplate layouts: (n_rows, n_cols) for each supported plate size (number of wells).
PLATE_LAYOUTS = {
    96: (8, 12),
    384: (16, 24),
    1536: (32, 48),
}


def is_valid_threshold(value) -> bool:
    """
    Whether a value is usable as a z-score threshold: a finite, non-zero number.
    Booleans are excluded even though Python treats them as integers, and zero is excluded
    because coSMicQC treats it as negative, flagging every cell below the mean.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value) and value != 0


def validate_filter_conditions(conditions) -> list[str]:
    """
    Check the structure of the outlier conditions loaded from the settings file.
    Returns a list of error messages, so that every problem can be reported at once.
    """
    if not isinstance(conditions, list):
        return ["The settings file must be a JSON array of outlier condition objects."]
    errors = []
    for position, condition in enumerate(conditions, start=1):
        label = f"Outlier condition {position}"
        if not isinstance(condition, dict) or {"name", "thresholds"} - condition.keys():
            errors.append(f"{label}: must have 'name' and 'thresholds' keys.")
            continue
        if not isinstance(condition["name"], str) or not condition["name"]:
            errors.append(f"{label}: 'name' must be a non-empty string.")
        else:
            label = f"{label} ('{condition['name']}')"
        if not isinstance(condition["thresholds"], dict) or not condition["thresholds"]:
            errors.append(
                f"{label}: 'thresholds' must be a non-empty mapping of feature names to z-scores."
            )
            continue
        for feature, value in condition["thresholds"].items():
            if not is_valid_threshold(value):
                errors.append(
                    f"{label}: threshold for '{feature}' must be a non-zero number, got {json.dumps(value)}."
                )
    # outlier counts and skips are reported by name, so names must be unique
    names = [
        condition["name"]
        for condition in conditions
        if isinstance(condition, dict) and isinstance(condition.get("name"), str)
    ]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    for name in duplicates:
        errors.append(f"Outlier condition name '{name}' is used more than once.")
    return errors


def write_versions(task_process: str):
    with open("versions.yml", "w") as f:
        f.write(f'"{task_process}":\\n')
        f.write(f"    python: {sys.version.split()[0]}\\n")
        f.write(f"    cosmicqc: {version('cosmicqc')}\\n")
        f.write(f"    pandas: {version('pandas')}\\n")


def row_letters_to_index(row_letters: str) -> int:
    """Convert a alphabetical row label ('A', ..., 'H', ..., 'AB', ...) to a 1-based index."""
    index = 0
    for char in row_letters.upper():
        index = index * 26 + (ord(char) - ord("A") + 1)
    return index


def parse_well_positions(wells: list[str]) -> dict[str, tuple[int, int]]:
    """
    Given an iterable of well ids like 'A01', 'H12', 'AB28', return a dictionary of each well id
    and its 1-based (row, column) position on the plate.
    """
    well_id_pattern = re.compile(r"([A-Za-z]+)([0-9]+)")
    positions = {}
    for well in wells:
        match = well_id_pattern.fullmatch(well)
        if not match:
            raise ValueError(f"Could not parse well id '{well}' into row/column")
        row_letters, col_digits = match.groups()
        positions[well] = (row_letters_to_index(row_letters), int(col_digits))
    return positions


def find_unexpected_wells(
    positions: dict[str, tuple[int, int]], plate_size: int
) -> list[str]:
    """Return the wells (sorted) whose row or column is beyond the layout of a plate of the given size."""
    n_rows, n_cols = PLATE_LAYOUTS[plate_size]
    return sorted(
        well for well, (row, col) in positions.items() if row > n_rows or col > n_cols
    )


def find_smaller_plate_size(
    positions: dict[str, tuple[int, int]], plate_size: int
) -> int | None:
    """
    Return the smallest standard plate size below the given one that still holds every well,
    or None if no smaller plate does.
    """
    for smaller_size in sorted(PLATE_LAYOUTS):
        if smaller_size >= plate_size:
            break
        if not find_unexpected_wells(positions, smaller_size):
            return smaller_size
    return None


def find_edge_wells(positions: dict[str, tuple[int, int]], plate_size: int) -> set[str]:
    """
    Return the subset of wells that fall in the outermost rows or columns of a plate of the given size.

    This function assumes that all wells in a plate are filled with media, so that the wells
    in the outermost rows and columns are the ones exposed to edge effects.
    """
    n_rows, n_cols = PLATE_LAYOUTS[plate_size]
    return {
        well
        for well, (row, col) in positions.items()
        if row in (1, n_rows) or col in (1, n_cols)
    }


def find_skip_reason(df: pd.DataFrame, features: list[str]) -> dict | None:
    """
    Return why an outlier condition with these features can't be scored on the cells in df,
    as {"reason": ..., "features": [...]}, or None if it can be scored.
    Reasons, checked in order:
    - no_cells: df has no cells
    - missing_features: some features are not columns of df
    - all_nan: some features have missing values in every cell
    - no_complete_cells: every cell has a missing value in at least one of the features
      (coSMicQC drops those cells before scoring, so none would be left)
    """
    if len(df) == 0:
        return {"reason": "no_cells", "features": []}
    missing = [feature for feature in features if feature not in df.columns]
    if missing:
        return {"reason": "missing_features", "features": missing}
    all_nan = [feature for feature in features if df[feature].isna().all()]
    if all_nan:
        return {"reason": "all_nan", "features": all_nan}
    if df[features].dropna().empty:
        nan_features = [feature for feature in features if df[feature].isna().any()]
        return {"reason": "no_complete_cells", "features": nan_features}
    return None


def format_skip_warning(name: str, skip: dict) -> str:
    """Format a warning message for a skipped outlier condition."""
    features = ", ".join(skip["features"])
    if skip["reason"] == "missing_features":
        detail = f"features not found in the profiles: {features}"
    elif skip["reason"] == "all_nan":
        detail = f"features with missing values in every cell: {features}"
    else:
        detail = f"no cell has values for all of these features: {features}"
    return f"Outlier condition '{name}' was skipped; {detail}."


def count_missing_values(
    df: pd.DataFrame, features: list[str]
) -> tuple[int, list[str]]:
    """
    Return the number of cells with a missing value in any of the features,
    and the features that have missing values.
    """
    missing = df[features].isna()
    nan_features = [feature for feature in features if missing[feature].any()]
    return int(missing.any(axis=1).sum()), nan_features


def main():
    # capture input variables from Nextflow
    parquet_file = "${parquet_file}"
    filter_settings_file = "${cosmicqc_filter_file}"
    plate_id = "${meta.plate_id}"
    task_process = "${task.process}"
    edge_wells_included = "${meta.edge_wells_included}" == "true"
    # the plate size from the samplesheet (96, 384, or 1536), or the default when it was left blank
    plate_size = int("${meta.plate_size}")
    plate_size_declared = "${meta.plate_size_declared}" == "true"

    with open(filter_settings_file) as f:
        filter_conditions = json.load(f)
    settings_errors = validate_filter_conditions(filter_conditions)
    if settings_errors:
        print(
            f"Invalid outlier condition settings in {filter_settings_file}:",
            file=sys.stderr,
        )
        for message in settings_errors:
            print(f"- {message}", file=sys.stderr)
        sys.exit(1)

    df = pd.read_parquet(parquet_file)
    # cosmicqc returns outliers as a CytoDataFrame, which scans text columns for image file names;
    # that scan fails on pandas string dtypes (e.g. string[pyarrow] columns from annotation)
    # when a condition finds no outliers, so use plain object strings
    df = df.astype({col: object for col in df.select_dtypes(include="string").columns})

    # check for required metadata columns and include any optional ones that are present
    missing_metadata = set(REQUIRED_METADATA) - set(df.columns)
    if missing_metadata:
        raise ValueError(
            f"Input parquet file is missing required metadata columns: {missing_metadata}"
        )
    metadata_cols = REQUIRED_METADATA + [
        col for col in OPTIONAL_METADATA if col in df.columns
    ]

    # every well must fit the layout of the plate size from the samplesheet,
    # whether or not edge wells are removed
    if plate_size not in PLATE_LAYOUTS:
        raise ValueError(
            f"Plate '{plate_id}': plate size must be one of {sorted(PLATE_LAYOUTS)}, got {plate_size}."
        )
    well_positions = parse_well_positions(df["Metadata_Well"].unique())
    unexpected_wells = find_unexpected_wells(well_positions, plate_size)
    if unexpected_wells:
        n_rows, n_cols = PLATE_LAYOUTS[plate_size]
        size_source = (
            "from the samplesheet"
            if plate_size_declared
            else "the default, as the samplesheet has no plate_size for this plate"
        )
        print(
            f"Plate '{plate_id}': {len(unexpected_wells)} well(s) do not fit a {plate_size}-well plate"
            f" ({n_rows} rows by {n_cols} columns), the plate size {size_source}:"
            f" {', '.join(unexpected_wells)}."
            " Set plate_size for this plate in the samplesheet to 96, 384, or 1536.",
            file=sys.stderr,
        )
        sys.exit(1)

    warning_messages = []

    # optionally drop wells on the border of the plate before coSMicQC outlier detection.
    # edge wells are the outermost rows and columns of a standard plate layout of the given size.
    cells_before_edge_filter = len(df)
    removed_edge_wells = []
    if not edge_wells_included and cells_before_edge_filter > 0:
        # a plate left at the default size whose wells all fit a smaller plate may be a smaller
        # plate, which would have different edge wells
        if not plate_size_declared:
            smaller_size = find_smaller_plate_size(well_positions, plate_size)
            if smaller_size is not None:
                warning_messages.append(
                    f"No plate_size was given in the samplesheet, so edge wells were removed as for a"
                    f" {plate_size}-well plate, but every well fits a {smaller_size}-well plate."
                    f" If this is a {smaller_size}-well plate, set plate_size to {smaller_size} in the samplesheet;"
                    f" if not, set it to {plate_size} to remove this warning."
                )
        removed_edge_wells = sorted(find_edge_wells(well_positions, plate_size))
        df = df[~df["Metadata_Well"].isin(removed_edge_wells)]

    # cell_count reflects the population after edge-well removal (if any), since that's the
    # population coSMicQC's outlier detection uses
    cell_count = len(df)

    if cells_before_edge_filter == 0:
        warning_messages.append(
            "The plate has no cells, so no outlier conditions were applied."
        )
    elif cell_count == 0:
        warning_messages.append(
            "No cells remain after removing edge wells, so no outlier conditions were applied."
        )

    # apply the filter conditions and collect outliers for summary output
    outlier_dataframes = []
    condition_outlier_counts = {}
    skipped_conditions = {}
    for condition in filter_conditions:
        name = condition["name"]
        features = list(condition["thresholds"])
        # coSMicQC fails with no cells, so conditions that can't be scored are skipped
        skip = find_skip_reason(df, features)
        if skip:
            skipped_conditions[name] = skip
            if skip["reason"] != "no_cells":
                warning_messages.append(format_skip_warning(name, skip))
            continue
        # coSMicQC drops cells with missing values before scoring, so they are never flagged
        nan_cells, nan_features = count_missing_values(df, features)
        if nan_cells > 0:
            warning_messages.append(
                f"Outlier condition '{name}': {nan_cells} cell(s) with missing values"
                f" in {', '.join(nan_features)} not evaluated by this condition."
            )
        outliers = cosmicqc.find_outliers(
            df=df,
            metadata_columns=metadata_cols,
            feature_thresholds=condition["thresholds"],
        )
        outlier_dataframes.append((name, outliers))
        condition_outlier_counts[name] = len(outliers)

    if cell_count > 0 and filter_conditions and not condition_outlier_counts:
        warning_messages.append(
            "Every outlier condition was skipped, so no outlier cells were removed."
        )

    # add a column with the condition name to each outlier dataframe
    # drop empty dataframes to avoid concatenation errors
    labeled_outliers = [
        outliers.assign(cosmicqc_condition=name)
        for name, outliers in outlier_dataframes
        if len(outliers) > 0
    ]
    if labeled_outliers:
        # concatenate all outliers and aggregate by cell index to combine conditions
        combined = pd.concat(labeled_outliers)
        # build a pandas aggregation dict that takes
        # - the first value for metadata columns (will all be the same for a given cell)
        # - concatenated condition list for the failure reasons (in case a cell fails multiple conditions)
        agg_dict = {col: "first" for col in metadata_cols}
        agg_dict["cosmicqc_condition"] = lambda x: ";".join(sorted(x.unique()))
        ## aggregate to get one row per outlier cell, with all conditions that flagged it combined in the cosmicqc_condition column
        outlier_summary = combined.groupby(combined.index).agg(agg_dict)
        outlier_indices = outlier_summary.index
    else:
        # if no outliers, create an empty dataframe with the correct columns for consistency
        outlier_summary = pd.DataFrame(columns=metadata_cols + ["cosmicqc_condition"])
        outlier_indices = pd.Index([])

    # create the filtered dataframe by dropping outlier rows from the original dataframe
    df_filtered = df.drop(outlier_indices)
    # "NA" when there were no cells to compute a fraction from (bare NaN isn't valid JSON and
    # can't be parsed downstream by Nextflow's JsonSlurper, so we use a quoted string instead)
    fraction_removed = len(outlier_indices) / cell_count if cell_count > 0 else "NA"
    if cell_count > 0 and len(df_filtered) == 0:
        warning_messages.append(
            "Every cell was removed as an outlier, so no cells remain for this plate."
        )

    # create a QC summary object
    qc_summary = {
        "plate_id": plate_id,
        "filter_settings": filter_conditions,
        "cosmicqc_filtering": {
            "cells_input": cell_count,
            "cells_output": len(df_filtered),
            "fraction_removed": fraction_removed,
            "condition_outlier_counts": condition_outlier_counts,
            "skipped_conditions": skipped_conditions,
        },
        "edge_filtering": {
            "edge_wells_included": edge_wells_included,
            "plate_size": plate_size,
            "wells_removed": len(removed_edge_wells),
            "edge_wells": removed_edge_wells,
            "cells_input": cells_before_edge_filter,
            "cells_output": cell_count,
        },
    }

    # save outputs
    df_filtered.to_parquet(f"filtered_{plate_id}.parquet", index=False)
    # include the index for outlier summary since we should be able to use it to link back
    # to the original dataframe when building a QC report
    outlier_summary.to_csv(f"cosmicqc_outliers_{plate_id}.csv.gz", index=True)
    with open(f"cosmicqc_summary_{plate_id}.json", "w") as f:
        json.dump(qc_summary, f, indent=2)
    # the warnings file is only written when there are warnings
    if warning_messages:
        with open(f"{plate_id}_cosmicqc_warnings.txt", "w") as f:
            for message in warning_messages:
                print(f"WARNING: {message}", file=sys.stderr)
                f.write(f"{message}\\n")

    write_versions(task_process)


if __name__ == "__main__":
    main()
