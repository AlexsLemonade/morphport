---
Status: accepted (partly supersedes Decision-001)
---

# Score and summarize test conditions once per comparison set

Phenotypic activity is currently scored per analysis group, with per-group feature selection and a per-group multiple-testing family, so a treatment that appears in several groups (e.g. all compounds vs. DMSO, and the compounds of one mechanism of action vs. DMSO) gets a different score in each, and sometimes a different activity call.
In the simulated REPO1 screen, mAP scores agreed closely between those two groupings (correlation 0.998), but two calls near the threshold differed, from feature selection and correction alone.
We decided that a test condition is scored once per comparison set (see `docs/GLOSSARY.md`) that holds it, however many groupings include it, that features are selected once for all groupings in a project that share a comparison (or, at each aggregate level without a comparison column, a grouping column), and that analysis groups only shape display results: embeddings, clustering, and consensus similarity.
In a grouping, the grouping column and `groups` decide what is scored together; subgroups decide what is shown together.

- A **comparison** is fixed, within a project, by the comparison column, the comparison reference, and the grouping column.
  Groupings that share these share the comparison.
  Feature selection runs once per comparison, on the union of the wells its groupings include: their test conditions, their reference wells, and any `always_include` wells, including wells left out of display by named subgroups.
  So a test condition's profiles are comparable across comparison sets.
- A **comparison set** is one value of the grouping column, or one named group of its values, which are pooled (e.g. `neural: [A, B]` scores the treatments in cell types A and B together).
  A comparison set is identified by its name and its definition (the listed values of a named group, the value itself for `one_per_value`, or every value for `all_values`), not by the values observed after a grouping's filters; it holds the union of the test conditions its groupings include.
  Within a comparison, one name with different definitions is an error; within a grouping, two names for the same values is an error.
  A value of the grouping column whose wells are all reference wells (e.g. DMSO when comparing cell types within each treatment) forms no comparison set and no analysis group, and listing a reference value in a named group is an error.
- A grouping with a comparison column may leave out the grouping column, giving one comparison set per project.
  Its grouping column may not be the comparison column.
- Filters and `excluded` select which test conditions (and so which wells for feature selection) a grouping includes; subgroups (`subgroup_columns`, and a new `subgroups` key that takes the same forms as `groups` for a single subgroup column) only divide groups into analysis groups for display.
  A filter or subgroup column that varies within a test condition (e.g. a time point filter, or cell type as a subgroup when cell type is not the grouping column) is an error, unless it is the comparison column itself; this is checked on the comparison set's wells before filtering.
  Values left out of named subgroups are only left out of display, but a listed subgroup value that is never observed is an error.
  `always_include` adds wells to analysis groups and to feature selection, never to comparison sets, so they are shown but not scored.
- Analysis groups of a grouping with a comparison reference always include the reference wells of their comparison set, without listing them, even when named subgroups leave out the reference value.
- Reference normalization stays per plate, as in Decision-001, but runs once per comparison rather than once per analysis group.
  Each well is normalized to the reference wells on its plate that share its raw values in the grouping and comparison columns other than the reference column, so each cell type is normalized to its own reference wells, even in a pooled comparison set, and a well's normalized profile is the same in every comparison set that holds it.
  Features with no spread in the reference wells are dropped once per comparison, so every comparison set has the same features.
  Without a grouping column, wells are matched only on the comparison column (minus the reference column), so this form suits projects with a single cell type.
- Phenotypic activity is scored and corrected per comparison set, comparing wells across plates with the same matching as reference normalization.
  In a pooled comparison set, the score therefore measures how reproducible a test condition is within each cell type, not whether its effect is shared across them.
- Consensus profiles are built once per test condition in each comparison set; analysis groups produce no activity tables or consensus profiles of their own, and consensus similarity is computed per analysis group from its test conditions' consensus profiles.
- A grouping key, `annotation_columns`, carries platemap columns (e.g. mechanism of action) into the per-test-condition outputs, so results can be sliced by them.
- Comparisons without a reference follow the same model without reference normalization and activity.
- Groupings without a comparison column (including every per-cell grouping) select features once per project, aggregate level, and grouping column, on the union of the wells those groupings include; groupings with no grouping column share one feature selection per project and aggregate level.
  Their analysis groups, like those of comparisons, only shape display results, so a well has the same profile in every such group.
  For these groupings, the grouping column only decides which groupings share a feature selection, and `groups` only selects and divides wells for display, so display-only splits (e.g. per-cell groups for each time point) are written as subgroups.
- The per-cell copy of a `default` grouping with a comparison column is a grouping without one: it shares feature selection by grouping column, gets no reference wells, and is not checked against test conditions.
- Outputs of a comparison and a comparison set are named from the comparison column, reference, grouping column, and set name (e.g. `treatment_vs_DMSO__by_cell_type__cell_type=lineA`), not from a grouping name, since several groupings share them.

This replaces Decision-001's per-analysis-group reference normalization, and its matching on subgroup columns; its reasons for a separate reference normalization step, and its per-cell-type reference matching, still hold.

## Considered options

- **Keep scoring per analysis group** and document that results can differ between groups (the previous plan): simplest, but the same wells get different answers depending on how groups are defined.
- **An explicit key naming the grouping that scores** (e.g. `scored_by`): clear, but extra configuration for what can be derived from the comparison column, reference, and grouping column.
- **Score every value of the comparison column**, regardless of the groupings' filters: comparison sets would not change when filters change, but values that no grouping wants (e.g. excluded compounds) would still be scored.
- **Subgroup columns also separate comparison sets** (an earlier draft of this decision): sharing a mechanism view with an all-compounds grouping would need a separate key (e.g. `split_by`) to divide test conditions for display, and the same view written with subgroups would silently score again.
- **A separate key for the columns compared within** (e.g. `compare_within`), with the grouping column used only for display: the clearest split, but a third role beside grouping and subgroups, where the grouping column already reads as "within what".
- **Named groups bundle comparison sets for display rather than pooling them**: a group of cell types could show each cell type's scores side by side, but no grouping could score a group of cell types as a whole, and `groups` would mean pooling in some outputs and bundling in others.
- **Feature selection per comparison set**: features suited to each set's cells, but consensus profiles from different sets (e.g. a treatment in cell type A, and in a pooled set including A) would not be comparable.
- **Feature selection per analysis group for groupings without a comparison column** (the previous behavior): a well's profile would differ between the groups that include it, for no reason that comparisons do not share.
- **One feature selection per project and aggregate level, for every grouping**: each well would have exactly one profile per aggregate level, but there would be no way to tailor feature selection to a comparison or grouping column.
- **In pooled comparison sets, positives across cell types** (a test condition's wells in A are positives of its wells in B): this measures whether an effect is shared across cell types, a different question from per-cell-type reproducibility; it could be added later as a separate measure.

## Not yet supported

- Comparing within more than one column (e.g. cell type × time point), which would need a list-valued grouping column; other columns are pooled within each test condition (e.g. seeding density in the Atlas).
- A comparison reference defined by more than one column (e.g. every treatment at every time point against DMSO at 24 hours).
  When time points are on separate plates, most plates have no reference wells, so this needs reference normalization across plates; how to handle it is undecided.

## Consequences

- A comparison set's membership depends on its groupings, so adding a grouping that includes more test conditions, or loosening a filter, changes the set's multiple-testing family (and its comparison's feature selection) and can shift other test conditions' scores slightly.
  Likewise, adding a grouping without a comparison column can change the features of the other groupings that share its grouping column.
- A test condition that falls in more than one comparison set of a comparison (e.g. `drugA` in cell type A, both in set `A` and in a pooled set including A) is scored, and gets a consensus profile, in each.
- A well can have different features in a comparison's analysis groups and in a grouping without a comparison column, even when both use the same grouping column.
- Per-cell and other non-comparison results change too: analysis groups that ran their own feature selection now share one.
- A grouping column that is constant within each test condition, such as mechanism of action when comparing treatments, is valid but makes each mechanism its own comparison set; to view mechanisms within shared comparison sets, use it as a subgroup.
  Existing analysis groups files that compare within a subgroup column (e.g. cell type) must move it to the grouping column, and those that compare within named groups of the comparison column (e.g. treatments within each mechanism, with `grouping_column: treatment`) must use named subgroups instead.
- In a pooled comparison set, a test condition with different effects in its cell types can be called active while its consensus profile, which pools them, matches none of them.
- Activity and consensus profile results are no longer duplicated per analysis group; consumers slice the per-comparison-set outputs using the annotation columns.
- The phenotypic activity spec's guidance that activity may differ between groups, the consensus similarity design (per-group consensus profiles and feature selection), and `docs/output.md` (per-group feature selection, reference normalization, and activity) need revising.
- Output names for comparisons with several reference values, no grouping column, or no reference, and for raw values that are not safe in file names, are settled when comparison sets are built.
