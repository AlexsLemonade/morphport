# Analysis groups file format

This document specifies the format of the analysis groups file (`--analysis_groups_file`), which describes an experiment and how its profiles are divided into display groups.

> [!NOTE]
> This is the format being introduced in [#151](https://github.com/AlexsLemonade/morphport/issues/151).
> Until that work is complete, the pipeline and [`assets/analysis_groups_example.yaml`](../assets/analysis_groups_example.yaml) still use the previous format, which is described in earlier versions of this document.

An experiment is all the plates listed in one sample sheet.
Normalization, feature selection, and the scoring of test conditions are done once for the whole experiment.
Display groups only choose which profiles are embedded (PCA and UMAP) and clustered together: every display group uses the same features, the same feature values, and the same scores.

## Top-level structure

Two optional keys:

```yaml
experiment: <experiment settings>
groupings:
  - <grouping entry>
```

If no analysis groups file is given, the experiment uses the default settings (no test conditions), and each aggregate level (`cell` and `well`) gets a single display group containing all of the experiment's profiles.

Column names may be written with or without the `Metadata_` prefix throughout (the prefix is added automatically if missing).
Values are compared to the platemap as text, but YAML converts some unquoted values to other types first.
For example, `0.10` becomes `0.1`, `010` becomes `8`, `yes` becomes `true`, and `2024-01-01` becomes a date.
Quote values like these (e.g., `exclude: { dose: ["0.10"] }`) so they match the platemap exactly.

Wherever a column takes a list of values, a single value may be written without brackets (`treatment: DMSO` is the same as `treatment: [DMSO]`).
The same is true of `test_condition_columns` with a single column.

## Experiment settings

```yaml
experiment:
  normalization_reference: # optional; default is all wells on each plate
    treatment: DMSO
  test_condition_columns: treatment # optional
  map_reference: # optional; if not included, no mAP scores are calculated; requires test_condition_columns
    treatment: DMSO
```

Every key is optional, and every column named in the experiment settings must be present in every plate's platemap.
Details of each setting are below.

### `normalization_reference` (optional)

The wells that each plate is normalized against, given as one column and the reference value or a list of values.
Each plate's profiles (per-cell and per-well) are normalized to the profiles from that plate's matching wells.
Without it, each plate is normalized to all of its wells.

Typical choices are a reference cell line that is on every plate of a cell line atlas (`cell_type: U2OS`), or the solvent control wells of a compound screen (`treatment: DMSO`).
A plate with no matching wells cannot be normalized, which is an **error**.

### `test_condition_columns` (optional)

One column, or a list of columns, whose values identify the experiment's test conditions.
Per-well profiles that share a value in every test condition column are replicates of one test condition.
Each test condition gets one consensus profile, and, if there is an mAP reference, one phenotypic activity (mAP) score.

- `test_condition_columns: treatment` makes each treatment in a screen a test condition.
- `test_condition_columns: [treatment, dose]` makes each dose of each treatment its own test condition.
- `test_condition_columns: cell_type` makes each cell line in an atlas a test condition.

Consensus profiles and mAP scores use per-well profiles only.

### `map_reference` (optional)

The wells that test conditions are measured against when scoring phenotypic activity, given as one column and its value or list of values.
This is usually a control such as DMSO.
The column must be one of the test condition columns; naming any other column is an **error**.
For example, to compare cell lines treated with a single compound against their DMSO wells, use `test_condition_columns: [cell_type, treatment]` with `map_reference: { treatment: DMSO }`.

mAP reference wells are never a test condition, so they get no consensus profile and no mAP score.
Without `map_reference`, no mAP scores are calculated.
`map_reference` without `test_condition_columns` is an **error**, as is a listed value that appears in no platemap.

The mAP reference is separate from the normalization reference, though in a compound screen both are usually the DMSO wells.

## Grouping entry format

A display group is a subset of the experiment's profiles that is shown together in the final output (and expected to be shown on the website).
For each group, we will calculate embeddings (PCA and UMAP), cluster them, and produce output files.
A display group only selects profiles: the features, feature values, and scores it uses are those calculated for the whole experiment, so a well has the same values in every display group that includes it.
Display groups may overlap, and a well may be in any number of them.

Each grouping entry is a named rule that produces one or more display groups:

```yaml
- name: moa_by_cell_line # required
  aggregate_levels: [well] # optional; default is [cell, well]
  group_by: # optional; see "group_by" below
    cell_type: one_per_value
    treatment:
      kinase_inhibitor: [drugA, drugB]
      hdac_inhibitor: [drugD]
  filter: # optional
    timepoint: 24h
  always_include: # optional
    treatment: DMSO
  exclude: # optional
    treatment: drugC
```

### `name` (required)

A label for the grouping, used in error messages, logs, and the names of the display groups it produces.
Names must be unique, and may contain only letters, digits, `_`, and `-`, so they can be used safely in output paths.

### `aggregate_levels` (optional)

Which profiles the grouping applies to: `[cell]`, `[well]`, or both (the default).
With both, the grouping produces the same display groups twice, once from per-cell profiles and once from per-well profiles.

### `group_by` (optional)

A mapping from columns to the rule for dividing that column's values into groups.
A grouping with no `group_by` is one display group, containing the whole experiment or the part of it kept by `filter`.

Each column takes one of two forms:

**1. `one_per_value`**

One choice for each distinct value of the column in the data.

**2. Named sets of values**

```yaml
treatment:
  kinase_inhibitor: [drugA, drugB, drugC]
  hdac_inhibitor: [drugD, drugA]
```

One choice for each named set.
A value may be in more than one set, and its profiles are then in the groups for each of those sets.
This is how a drug with two mechanisms of action is shown under each one.
Set names follow the same rules as grouping names.

### `filter` (optional)

A mapping from columns to the values to **keep**.
Only profiles that match the listed values in every `filter` column are used by the grouping.

```yaml
filter:
  timepoint: 24h
  treatment: [DMSO, untreated]
```

`filter` never divides the grouping into more groups, and it is applied first, to every profile, including those of `always_include` values.
A column may be in both `filter` and `group_by`: with `cell_type: one_per_value`, `filter: { cell_type: [lineA, lineB] }` gives one group for each of those two cell types only.

Columns that are not named in `group_by`, `filter`, or `exclude` are not used: profiles with any value of those columns are included.

### How display groups are formed

The grouping produces one display group for every combination of one choice from each `group_by` column, restricted to the profiles kept by `filter`.
In the entry above, with cell types `lineA` and `lineB` in the data, there are four display groups:

| `cell_type` | `treatment`        | Wells in the group                       |
| ----------- | ------------------ | ---------------------------------------- |
| `lineA`     | `kinase_inhibitor` | `lineA` wells with drugA, drugB, or DMSO |
| `lineA`     | `hdac_inhibitor`   | `lineA` wells with drugD or DMSO         |
| `lineB`     | `kinase_inhibitor` | `lineB` wells with drugA, drugB, or DMSO |
| `lineB`     | `hdac_inhibitor`   | `lineB` wells with drugD or DMSO         |

All four include only wells at the `24h` time point.

A combination with no profiles produces no display group; this is noted in the log and is not an error.
Each display group is named by a group tag made from the aggregate level, the grouping name, and its choices, with columns in the order they are listed in `group_by` (e.g., `well__moa_by_cell_line__cell_type=lineA__treatment=kinase_inhibitor`).

### `always_include` (optional)

A mapping from columns to values whose profiles join **every** display group of the grouping, whatever the group's own choice for that column.
The profiles must still match the group's choices in every other column, and pass `filter`: in the example above, each group gets the DMSO wells of its own cell type at `24h`.

Values listed in `always_include` do not form a choice of their own.
With `treatment: one_per_value` and `always_include: { treatment: DMSO }`, there is one group per drug, each also containing DMSO wells, and no DMSO-only group.
For the same reason, an `always_include` value may not also be listed in a named set; that is an **error**.

Every `always_include` column must also be a `group_by` column; naming any other column is an **error**, since the groups have no choice in that column to add to.

### `exclude` (optional)

A mapping from columns to values that are in **no** display group of the grouping.
It may name any column, whether or not the column is in `group_by` or `filter`.
Use it to drop values from a `one_per_value` column, or to account for values that are deliberately left out of named sets, such as drugs with no known mechanism of action.

### Accounting for all values

For a column with named sets, every value of that column in the data (after `filter` is applied) **must** appear in a named set, in `always_include`, or in `exclude`.
A value in none of these is an **error**, so that a value that should have been in a set is not silently dropped.

Any value written in the file (in a named set, `filter`, `always_include`, or `exclude`) that appears in no platemap is also an **error**, since it is most likely a typo.

### Blank values

Blank platemap cells (empty or only whitespace) are read as the value `_NA_`.
Wells with a blank value in a `group_by` column are left out of the grouping, with a warning naming the column and plates; they do not form a group and do not need to be accounted for.
`filter` may select blank values (e.g., `filter: { dose: _NA_ }` keeps only wells with a blank dose).
Listing `_NA_` or an empty string anywhere else is an **error**.

## Full examples

A cell line atlas, with untreated cells and U2OS on every plate:

```yaml
experiment:
  normalization_reference:
    cell_type: U2OS
  test_condition_columns: cell_type

groupings:
  # every cell line together
  - name: all_cell_lines

  # the cell lines of each cancer type, with U2OS shown in each for context
  - name: cancer_type
    group_by:
      cell_type:
        ewing_sarcoma: [A673, SK-N-MC]
        neuroblastoma: [CHP-134, SK-N-AS]
    always_include:
      cell_type: U2OS
```

A compound screen in a single cell line:

```yaml
experiment:
  normalization_reference:
    treatment: DMSO
  test_condition_columns: treatment
  map_reference:
    treatment: DMSO

groupings:
  # every treatment together, per-well profiles only
  - name: all_treatments
    aggregate_levels: [well]

  # the cells of each treatment, with the DMSO cells for comparison
  - name: treatment
    aggregate_levels: [cell]
    group_by:
      treatment: one_per_value
    always_include:
      treatment: DMSO

  # the compounds of each mechanism of action
  # drugE has no known mechanism, so it is explicitly excluded
  - name: moa
    group_by:
      treatment:
        kinase_inhibitor: [drugA, drugB, drugC]
        hdac_inhibitor: [drugD, drugA] # drugA has two known mechanisms
    always_include:
      treatment: DMSO
    exclude:
      treatment: drugE
```

## What this format does not (yet) support

- **References defined by more than one column.** The normalization reference and the mAP reference are each a single column, so there is no way to say "DMSO wells at 0h".
- **Removing wells from the experiment.** Every well that passes quality control, on every plate in the sample sheet, is part of the experiment and contributes to feature selection; `filter` and `exclude` only affect display groups.
  There is no way to use this file to leave wells out of the experiment by their platemap values (e.g., one time point).
  This could be added in the future by extending the `experiment` section with its own `filter` and `exclude` keys, applied before normalization and feature selection.
- **Separate settings for one display group.** A display group cannot have its own feature selection, normalization, or test conditions.
