# Analysis groups file format

This document specifies the format of the analysis groups file (`--analysis_groups_file`), which defines how partitioned data are combined into groups for downstream analysis.
A complete example is in [`assets/analysis_groups_example.yaml`](../assets/analysis_groups_example.yaml).

## Top-level structure

An optional `default` key, plus `cell` and/or `well` keys.
Each value is a list of grouping entries.
`default` groupings are added to both `cell` and `well`.
Duplicates are not merged: a `cell` or `well` grouping entry with the same `name` as a `default` grouping entry is an **error**, even if the two are identical.

```yaml
default:
  - <grouping entry>
cell:
  - <grouping entry>
well:
  - <grouping entry>
```

If no analysis groups file is given, no grouping or partitioning is performed: each aggregate level (`cell` and `well`) gets a single group containing all of a project's data.

## Grouping entry format

Every grouping entry is a YAML object with the keys below.
Only `name` is always required, and `groups` is required with `grouping_column`; the rest are optional.
This entry uses every key: it compares treatments with DMSO within each cell type, and shows the results by mechanism of action.
Each key's section below explains how it is used.

```yaml
- name: moa_by_cell_type # labels the grouping's groups and outputs
  grouping_column: cell_type # compare within each cell type
  groups: one_per_value # one group (and comparison set) per cell type
  always_include: [U2-OS] # show U2-OS wells (with the same treatments) in every group
  excluded: [lineD] # leave out one cell type
  filter: { library: [REPO1] } # only wells from one compound library
  comparison_column: treatment # compare treatments
  reference_values: [DMSO] # against DMSO wells
  reference_column: treatment # the column DMSO is found in
  subgroup_columns: [treatment] # show each group divided by treatment
  subgroups: # into named groups of treatments
    kinase_inhibitor: [drugA, drugB]
    hdac_inhibitor: [drugD]
```

Values are compared to the platemap as text, but YAML converts some unquoted values to other types first.
For example, `0.10` becomes `0.1`, `010` becomes `8`, `yes` becomes `true`, and `2024-01-01` becomes a date.
Quote values like these (e.g., `excluded: ["0.10"]`) so they match the platemap exactly.

### What is processed together, and what is shown together

The keys of a grouping entry decide three things.

- **What is processed together**, set by `grouping_column` and, with a `comparison_column`, `groups`.
  Groupings in a project that share a grouping column (and, when they compare, a comparison column and reference) share one feature selection, so a well's profile is the same in each of their groups.
  With a `comparison_column`, each group is also a **comparison set**: its wells are normalized to their reference wells, and each test condition's phenotypic activity (its mAP, p-value, and active call, corrected for multiple testing across the comparison set) is calculated there, once, however many groupings include that comparison set.
  Without one, `groups` only selects and divides wells for display.
- **Which wells are included**, set by `filter`, `excluded`, the values named in `groups`, and `always_include`.
  Features are selected from every well that any of the sharing groupings includes, so changing these can change the features of the other groupings too.
  With a `comparison_column`, `filter`, `excluded`, and `groups` also choose the test conditions in each comparison set, which changes the multiple-testing correction of their phenotypic activity p-values and active calls; `always_include` wells are shown, but never part of a comparison set.
- **What is shown together**, set by `subgroup_columns` and `subgroups`.
  Subgroups divide each group into the analysis groups used for display analyses, such as embeddings and clustering, but never change which wells are used for feature selection, reference normalization, or phenotypic activity.

For example, with treatments compared to DMSO within each cell type, and a second grouping that shows the same treatments by mechanism of action:

```yaml
well:
  - name: treatments_vs_dmso
    grouping_column: cell_type
    groups: one_per_value
    comparison_column: treatment
    reference_values: [DMSO]

  - name: treatments_by_moa
    grouping_column: cell_type
    groups: one_per_value
    comparison_column: treatment
    reference_values: [DMSO]
    subgroup_columns: [moa]
```

| Grouping             | Comparison sets (phenotypic activity) | Analysis groups (shown together)                                      |
| -------------------- | ------------------------------------- | --------------------------------------------------------------------- |
| `treatments_vs_dmso` | `lineA`, `lineB`                      | `lineA`, `lineB`                                                      |
| `treatments_by_moa`  | `lineA`, `lineB` (the same sets)      | `lineA` × `kinase_inhibitor`, `lineA` × `hdac_inhibitor`, `lineB` × … |

Each treatment's phenotypic activity is calculated once within its cell type, and the mechanism groups show those results: adding `subgroup_columns: [moa]` changes only what is shown.
If `moa` were the grouping column instead, each mechanism would be its own comparison set, and its treatments' phenotypic activity would be calculated again, with feature selection and a multiple-testing correction limited to that mechanism's treatments.

Groupings without a `comparison_column` work the same way, but have no comparison sets, so they affect only feature selection and the display analyses.
To show the cells at each time point separately, while selecting features across all of them, use a subgroup:

```yaml
cell:
  # One subgroup per time point, sharing one feature selection
  - name: cells_by_time
    subgroup_columns: [timepoint]
```

This gives one analysis group per time point for embeddings and clustering.
Its features are selected once, from the cells at every time point, together with any other groupings that have no grouping column.

### `name` (required)

A label for the grouping itself, distinct from the group names inside `groups`, which name individual value-set groups.
It identifies the grouping in error messages and logs, and labels the groups the grouping produces.

Names must be unique within an aggregate level, counting the `default` groupings added to that aggregate level; a duplicate is an **error**.
The same name may be used in both `cell` and `well`.
Names may contain only letters, digits, `_`, and `-`, so they can be used safely in output paths.

### `grouping_column` (optional)

Exactly one metadata column, with or without the `Metadata_` prefix (the prefix is added automatically if missing).
It sets what is processed together (see "What is processed together, and what is shown together" above):

- With a `comparison_column`, each value of the grouping column, or each named group of its values, is a comparison set: the comparisons happen _within_ it (e.g., treatments within each cell type).
- Without one, it decides which groupings share a feature selection.

A grouping without a `grouping_column` has a single group of all its wells (divided by any subgroups), and `groups`, `always_include`, and `excluded` are an **error**.
With a `comparison_column`, it compares across the whole project in one comparison set, and wells are not matched to reference wells of their own cell type (see `comparison_column`), so this suits projects with a single cell type.

A single grouping names only one column; there is no comma-separated or list form, so comparing within combinations of columns is not yet supported (see the end of this document).
To divide a grouping's groups by other columns for display, use `subgroup_columns`.

### `groups` (required with `grouping_column`)

No implicit default: every grouping with a grouping column must state how its values become groups.
Three forms:

**1. `groups: one_per_value`**

One analysis group per distinct value observed in the data for this column.
With a `comparison_column`, each value is its own comparison set.

**2. An explicit mapping of group name → list of values**

```yaml
groups:
  kinase_inhibitor: [drugA, drugB, drugC]
  hdac_inhibitor: [drugD]
```

Each key is a group name; each value is the list of raw column values that belong to that group.
A value may appear in more than one named group — the resulting profiles belong to both groups (fan-out), not one or the other.
This is how a drug with two mechanisms of action ends up correctly analyzed under each one.

With a `comparison_column`, each named group is one comparison set that pools its values.
For example, `groups: {neural: [lineA, lineB]}` with treatments compared to DMSO calculates each treatment's phenotypic activity once across the wells of both cell types, with each well still measured against the DMSO wells of its own cell type.
Groupings in the same comparison share a comparison set when it has the same name and definition: the same listed values for a named group, the same value for `one_per_value`, or `all_values`.
The comparison set holds every test condition any of those groupings includes, even if their filters differ.
Using one name for different listed values in groupings with the same comparison column, reference, and grouping column is an **error**, since their results would be indistinguishable, and so is giving the same values two names within one grouping.
A named group may not list a reference value (e.g., DMSO when comparing cell types within each treatment); that is an **error**.

**3. `groups: all_values`**

A single group, named `all_values`, containing every value observed in the data for this column.
This is how to pool data across a column rather than split by it, without having to list every value.
Combined with `filter`, it gives a single group of a subset of the data:

```yaml
- name: dmso_all_cell_lines
  grouping_column: cell_type
  filter:
    treatment: [DMSO]
  groups: all_values
```

This produces one group containing the DMSO wells from every cell line, including any cell lines added to the data later.
With a `comparison_column`, the single group is one comparison set pooling every value.

### `always_include` (optional)

A list of values whose data joins **every** group this grouping produces, instead of being assigned to groups by value.
Works with `groups: one_per_value` and named `groups`.
Two examples:

- Named groups: `always_include: [DMSO]` alongside MoA groups means DMSO's profiles appear in the `kinase_inhibitor` group, the `hdac_inhibitor` group, and any other named group in this grouping.
- `one_per_value`: `always_include: [DMSO]` means every per-treatment group (one per distinct treatment value) also includes DMSO's profiles, so each drug is shown alongside DMSO.

Values listed in `always_include` do **not** form a group of their own.
A DMSO-only group would duplicate what every other group already contains, so with `one_per_value`, `always_include: [DMSO]` produces only the per-drug groups.
For the same reason, an `always_include` value may not also be listed in a named group: that is an **error**.
If a standalone group of the `always_include` values is also wanted, add a separate grouping entry for it (e.g., using `filter`).

With `groups: all_values`, every value is already in the single group, so `always_include` has no effect; it is a **warning** rather than an error.

With a `comparison_column`, `always_include` adds wells to the analysis groups and to the comparison's feature selection, but never to comparison sets, so they do not affect phenotypic activity.
Reference wells are already added to every analysis group of a grouping with `reference_values`, so listing reference values here has no effect.

### `excluded` (optional)

A list of values that deliberately produce or join **no** group under this grouping.
It is not the opposite of `always_include`: an excluded value is left out of this grouping entirely, rather than forming its own group or being left out of only some groups.
This is primarily designed to capture values that are excluded from groupings, such as drugs for which no MoA is defined, so that we can catch errors quickly when there are values that are not listed in the grouping sets but _should_ have been.

### Accounting for all grouping values

When `groups` is an explicit name → value-set mapping, every value observed in the data for that grouping column **must** appear in at least one of: a named group, `always_include`, or `excluded`.
A value that appears in none of these is an **error**, not a warning — the pipeline should fail rather than silently produce an incomplete or surprising set of groups.
Because it rests on observed values, this check cannot run until the platemaps have been read (see "How errors are raised").
This is exactly what `excluded` is for: a deliberately-unmapped value (e.g., a rarely-used compound with no known MoA yet) is listed there to satisfy the accounting rule without being part of any group.

This rule does not apply to `groups: one_per_value` or `groups: all_values` — every observed value automatically forms or joins a group, so there is no "unaccounted for" case.
`excluded` still works there, but purely as an opt-out (a value that shouldn't form or join a group), never as error-avoidance.

### `filter` (optional)

Allows selecting rows to include in the grouping sets, applied **before** any grouping happens.
Where `always_include` and `excluded` act on the values of `grouping_column`, `filter` acts on _other_ metadata columns — it is what lets a grouping say "group by cell line, but only in untreated wells."

```yaml
filter:
  treatment: [DMSO, untreated]
```

Each key is a metadata column (with or without the `Metadata_` prefix, same normalization as `grouping_column`); each value is the list of column values to **keep**.
Rows must match the expected values for all listed columns to be included.
Listing a single value still requires list form (`treatment: [DMSO]`), so the shape is uniform.

`filter` must not name the grouping's own `grouping_column`; use `excluded` to drop values of that column.

With a `comparison_column`, a filter only selects which test conditions the grouping includes, so each filter column must have a single value within each test condition, checked across all of the test condition's wells before filtering; otherwise it is an **error**.
For example, with treatments compared within each cell type, `filter: {timepoint: [24h]}` is an error if a treatment has wells at more than one time point in a cell type, since it would split that treatment's replicates.
To compare within each time point instead, use `timepoint` as the grouping column.
Filters never remove reference wells from a comparison set.

Like `excluded`, a filter changes which wells feature selection uses, for this grouping and every grouping that shares its feature selection, and with a `comparison_column`, which test conditions each comparison set includes, and so the multiple-testing correction of their phenotypic activity.

#### How `filter` interacts with everything else

- **It applies first, and to all rows.** `always_include` values are subject to the filter too — a grouping with `filter: {timepoint: [24h]}` and `always_include: [DMSO]` contributes no DMSO rows if DMSO never appears at 24h. That is a mistake and should be an **error** rather than a silent empty contribution. Detecting it takes observed values; see "How errors are raised" below.
- **"Observed values" means observed after filtering.** Both the per-value group enumeration of `one_per_value` and the accounting rule for named `groups` consider only values present in the filtered rows. A treatment value that exists in the data but is filtered out of this grouping does not need to be mentioned in `excluded` to satisfy the accounting rule.
- **A grouping whose filter matches no rows is an error.** A filter naming a value that never appears in the data is far more likely to be a typo than an intentional empty group.
- **A filter column missing from any platemap is an error.** This is specific to `filter`. `enumeratePlatemapPartitionValues` encodes a column absent from a given platemap as the sentinel `_Absent_`, which matches no ordinary filter value — so a plate whose platemap happens to omit `treatment` would contribute **zero rows** to a `filter: {treatment: [...]}` grouping, silently, while other plates matched normally. Grouping columns degrade gracefully here (the rows form an `_Absent_` group and are still visible); filters just drop the data. Every filter column must therefore be present in _every_ plate's platemap.

### `comparison_column` (optional)

The column whose values are compared _within_ each comparison set (e.g., treatments within one cell type).
Per-well profiles that share a value are replicates of one test condition.
Setting it enables analyses that compare these values, such as profile similarity and mean average precision (mAP).

Exactly one metadata column, with the same `Metadata_` normalization as `grouping_column`.
The column is added to the partition columns, so that wells with different values are kept apart.

Comparisons use per-well profiles only:

- A grouping under `cell` with `comparison_column` is an **error**.
- A grouping under `default` with `comparison_column` runs comparisons for its `well` copy only; its `cell` copy ignores the key.

The comparison sets come from the grouping column: one per value, or one per named group (see `groups`); without a grouping column, the whole project is one comparison set.
It is therefore an **error** for `comparison_column` to be the `grouping_column`.
It may be a subgroup column, e.g., to show named groups of treatments (see "`subgroup_columns` and `subgroups`" below).

Groupings with the same comparison column, reference, and grouping column share their comparison: one feature selection, and comparison sets with the same name and values, each holding every test condition that any of the groupings includes.
Each test condition's phenotypic activity is calculated once in each comparison set that holds it, whichever groupings show it; with named groups that overlap, or a value in more than one named group, a test condition can be in more than one comparison set.

Within a comparison set, each test condition's wells are compared, across plates, with the reference wells of the same cell type: more precisely, with those that share their raw values (not named group names) in the grouping and comparison columns, other than the reference column.
Without a grouping column, only the comparison column (other than the reference column) is matched, so wells are compared with reference wells of every cell type.
In a pooled comparison set (a named group of cell types), each cell type's wells are therefore measured against that cell type's reference wells, and a test condition's mAP reflects how reproducible it is within each cell type.

`comparison_column` must be present in every platemap the grouping uses (after `filter`); a missing column is an **error**, as for `filter`.

Two examples, for the two directions of comparison:

```yaml
well:
  # Treatments compared within each cell type
  - name: treatments_by_cell_type
    grouping_column: cell_type
    groups: one_per_value
    comparison_column: treatment
    reference_values: [DMSO]

  # Cell types compared within each treatment
  # Each cell type's DMSO wells serve as its reference
  - name: cell_types_by_treatment
    grouping_column: treatment
    groups: one_per_value
    comparison_column: cell_type
    reference_column: treatment
    reference_values: [DMSO]
```

In the second example, the compared values are cell types, and each cell type's DMSO wells serve as its reference.
No comparison set or analysis group is formed for the DMSO value of the grouping column, since all of its wells are reference wells.

### `reference_values` and `reference_column` (optional)

The wells that the compared values are measured against, usually a control such as DMSO.
A well is a reference well if its value in `reference_column` is one of the `reference_values` (a list).
`reference_column` defaults to the `comparison_column`, so if the reference is a value of the compared column (e.g., treatments against DMSO), only `reference_values` is needed.
Set `reference_column` when the reference is in another column, e.g., to compare cell types against each cell type's own DMSO wells (`reference_column: treatment`).
For a screen without controls, a reference cell type also works, e.g., `comparison_column: cell_type` with `reference_values: [U2-OS]`.

The reference is a single column: there is currently no way to define it by more than one (e.g., DMSO wells at 0h).
To compare within each value of another column, such as a timepoint, use it as the `grouping_column`: each timepoint's wells are then compared with that timepoint's reference wells.

Reference wells serve as the baseline for the comparisons and are not compared themselves.
A comparison set's reference wells are found automatically, whatever the grouping's `filter`, `groups`, and `excluded`: they are the project's reference wells that match its wells as described under `comparison_column`.
They are also added to each of the grouping's analysis groups, for display, even when named `subgroups` do not list the reference value.
Comparison sets with `reference_values` are normalized to their reference wells (reference normalization) and used to calculate phenotypic activity; see the [output documentation](output.md#reference-normalization).

`reference_values` is only valid if `comparison_column` is specified, and `reference_column` only together with `reference_values`; otherwise it is an **error**.
The comparison column (and reference column, if different) is added to the partition columns, and must be present in every platemap the grouping uses (after `filter`); a missing column is an **error**.
Each listed value must be found in the data; a missing value is an **error**, since it is most likely a typo.
A comparison set or plate that happens to have no reference wells is not an error here; it is handled by the analyses that use the reference.

### `subgroup_columns` and `subgroups` (optional)

`subgroup_columns` is a list of other metadata columns that divide the grouping's analysis groups, for display.
Each group is divided by every observed value (or value combination) of the `subgroup_columns`, and every resulting analysis group is tagged with those values.
Subgroups never change which groupings share a feature selection, or which wells are in a comparison set.

```yaml
- name: moa_by_cell_line
  grouping_column: treatment
  groups:
    kinase_inhibitor: [drugA, drugB]
    hdac_inhibitor: [drugD]
  always_include: [DMSO]
  excluded: [drugC]
  subgroup_columns: [cell_type]
```

With two cell lines in the data, this produces four groups: `kinase_inhibitor` × `lineA`, `kinase_inhibitor` × `lineB`, `hdac_inhibitor` × `lineA`, and `hdac_inhibitor` × `lineB`.
Each contains only its own cell line's drug and DMSO wells.

Column names follow the same `Metadata_` normalization as `grouping_column`.
The value is always a list, even for a single column, matching `filter`.
`subgroup_columns` must not name the grouping's own `grouping_column`.

With `groups: one_per_value`, `grouping_column: treatment` with `subgroup_columns: [cell_type]` yields one group per observed (treatment, cell_type) pair.
Adding `always_include: [DMSO]` drops the DMSO pairs and adds each cell line's DMSO wells to that cell line's other groups.
With `groups: all_values`, it yields one group per subgroup value, each pooling every value of `grouping_column` within that subgroup.

**`subgroups`** sets how the values of a single subgroup column become subgroups, in the same three forms as `groups`: `one_per_value` (the default), `all_values`, or a mapping of subgroup names to lists of values.
It is an **error** with more than one subgroup column, where each combination of observed values is always its own subgroup.
A value listed in no named subgroup is left out of the grouping's analysis groups, but its wells are still used for feature selection (and, with a `comparison_column`, for phenotypic activity); there is no accounting rule, `always_include`, or `excluded` for subgroup values.
A listed value that is never observed in the grouping's wells is an **error**, since it is most likely a typo.

With a `comparison_column`, each subgroup column must have a single value within each test condition, or be the comparison column itself; otherwise it is an **error**.
The `cell` copy of a `default` grouping ignores the comparison keys, so it is not checked this way, and it gets no reference wells beyond those its keys select.
For example, named subgroups of the comparison column show groups of treatments within each cell type's comparison set:

```yaml
- name: moa_by_cell_type
  grouping_column: cell_type
  groups: one_per_value
  comparison_column: treatment
  reference_values: [DMSO]
  subgroup_columns: [treatment]
  subgroups:
    kinase_inhibitor: [drugA, drugB, drugC]
    hdac_inhibitor: [drugD, drugA]
```

Each treatment's phenotypic activity is calculated once within its cell type, and the analysis groups (`lineA` × `kinase_inhibitor`, and so on) each include their cell type's DMSO wells.
By contrast, `grouping_column: moa` with `subgroup_columns: [cell_type]` and `comparison_column: treatment` is an error: a treatment's wells in one mechanism span both cell types, so cell type would split its replicates.
Use `cell_type` as the grouping column and `moa` as a subgroup column instead.

#### How subgroups interact with everything else

- **They apply after `filter`.** Subgroups are enumerated from the filtered rows, so `filter` can restrict which subgroups exist: `filter: {cell_type: [lineA, lineB]}` with `subgroup_columns: [cell_type]` means "subdivide by cell line, but only for these two lines." Naming the same column in both is allowed.
- **`always_include` is applied within each subgroup.** In the `moa_by_cell_line` example above, each cell line's groups get DMSO wells (from that cell line), so every drug is shown alongside a matched control.
- **An `always_include` value missing from a subgroup is an error.** If a cell line has no DMSO wells, its groups would silently lack the shared control the grouping asked for. This is checked per subgroup, against observed values (Tier 2).
- **`excluded` and the accounting rule apply across all subgroups combined.** They are statements about values of `grouping_column`, regardless of subgroup: a value is accounted for if it is named anywhere in the grouping, and need not appear in every subgroup. A named group that happens to have no members in a particular subgroup simply produces no group for that subgroup.
- **Subgroup columns behave like grouping columns when absent from a platemap.** Rows from a plate whose platemap omits a `subgroup_columns` column form an `_Absent_` subgroup, the same graceful degradation as `grouping_column`, rather than being dropped as `filter` would.

### Blank values

Blank platemap cells (empty or only whitespace) are read as the value `_NA_`, and a cell that already contains `_NA_` is treated the same way.
Wells with a blank value in any column a grouping uses (its `grouping_column`, `subgroup_columns`, `comparison_column`, or `reference_column`) are left out of that grouping, with a warning naming the column and plates.
They do not form a `_NA_` group or subgroup, and they do not need to be accounted for in named `groups`.
For a grouping under `default`, this applies to both copies: the `cell` copy does not run comparisons at this time, but wells with a blank `comparison_column` or `reference_column` value are left out of it too, so both copies have the same members.

For a grouping with a `comparison_column`, a blank subgroup value only leaves a well out of the analysis groups: its test condition's phenotypic activity is still calculated, and reference wells are still used as references (e.g., DMSO wells with a blank mechanism of action).

- **Listing a blank value is an error.** `groups`, `subgroups`, `always_include`, `excluded`, and `reference_values` must not list `_NA_` or an empty string, since those wells are already left out.
- **Filters may select blank values.** `filter` columns are not checked for blanks, so `filter: {dose: [_NA_]}` keeps only wells with a blank dose.
- **A grouping with no rows left is an error.** If every row (after `filter`) has a blank value in one of these columns, the grouping would produce no groups.

## Full example

This is the same as [`assets/analysis_groups_example.yaml`](../assets/analysis_groups_example.yaml).

```yaml
default:
  # Every treatment value gets its own analysis group.
  - name: treatment
    grouping_column: treatment
    groups: one_per_value

cell:
  # One group per cell line, restricted to wells with no drug treatment.
  # With no grouping column, features are selected once for every such grouping,
  # and the subgroups only divide the groups for display.
  - name: untreated_cell_lines
    filter:
      treatment: [DMSO]
    subgroup_columns: [cell_type]

  # A single group of DMSO wells pooled across all cell lines.
  - name: dmso_all_cell_lines
    grouping_column: cell_type
    filter:
      treatment: [DMSO]
    groups: all_values

  # Grouping by mechanism of action.
  # DMSO is folded into every named group so each MoA is shown alongside the shared control.
  # drugE represents a treatment value that has no known MoA yet.
  # It is explicitly excluded so it doesn't trigger an "unaccounted for value" error.
  - name: moa_grouping
    grouping_column: treatment
    groups:
      kinase_inhibitor: [drugA, drugB, drugC]
      hdac_inhibitor: [drugD, drugA] # drugA has two known mechanisms
    always_include: [DMSO]
    excluded: [drugE]

  # Treatments (drugs) further split by cell line
  # DMSO joins each drug's group within its cell line, and does not form a group of its own
  - name: treatment_by_cell_line
    grouping_column: treatment
    groups: one_per_value
    always_include: [DMSO]
    subgroup_columns: [cell_type]

well:
  # Treatments are compared within each cell type,
  # each measured against the DMSO wells of its cell type
  - name: cell_type
    grouping_column: cell_type
    groups: one_per_value
    comparison_column: treatment
    reference_values: [DMSO]

  # The same comparison, shown by mechanism of action within each cell type.
  # It shares its comparison sets (and phenotypic activity results) with the cell_type grouping above;
  # the subgroups only divide the groups for display.
  - name: moa_by_cell_type
    grouping_column: cell_type
    groups: one_per_value
    comparison_column: treatment
    reference_values: [DMSO]
    subgroup_columns: [treatment]
    subgroups:
      kinase_inhibitor: [drugA, drugB, drugC]
      hdac_inhibitor: [drugD, drugA]

  # Treatments compared within two neural cell lines pooled together
  # Each treatment's phenotypic activity is calculated once across both cell lines,
  # with each well measured against the DMSO wells of its own cell line
  - name: neural_lines
    grouping_column: cell_type
    groups:
      neural: [lineA, lineB]
    comparison_column: treatment
    reference_values: [DMSO]

  # Comparisons in the other direction: the cell types within each treatment
  # Each cell type is measured against its own DMSO wells
  - name: cell_types_by_treatment
    grouping_column: treatment
    groups: one_per_value
    comparison_column: cell_type
    reference_column: treatment
    reference_values: [DMSO]
```

## What this format does not (yet) support

- **Negative filters.** `filter` is keep-only; there is no "every value except these" form.
  For the grouping column itself `excluded` covers it, and the motivating filters (control wells, a timepoint) are short enumerable lists.
  A column with many values where the exclusion list is shorter than the inclusion list would make the case for adding one.
- **`always_include` across subgroups.** `always_include` values are matched within each subgroup, so subgrouping by a column the controls don't share (e.g., `subgroup_columns: [cell_type, dose]`, where DMSO wells have no matching dose) leaves those subgroups without controls, which is an error.
  Workarounds are a combined grouping column in the platemap (e.g., `treatment_dose`), or a future key letting `always_include` ignore some subgroup columns (e.g., `always_include_across: [dose]`).
  For comparisons, reference wells are added automatically, so this applies only to wells shown alongside them.
- **Comparing within combinations of columns.** The grouping column is a single column, so there is no way to compare treatments within each cell type and time point at once.
  Other columns are pooled within each test condition (e.g., wells at different seeding densities in one cell line and time point are replicates of one test condition).
- **A reference defined by more than one column.** For example, there is no way to compare every treatment at every time point against DMSO wells at 24 hours.
  When time points are on separate plates, this would also need normalizing to reference wells on other plates.
