# morphport

morphport processes Cell Painting morphological profiling data for the Pediatric Cancer Cell Morphology Atlas (PCCMA), preparing it for display on the PCCMA portal.

## Language

### Inputs

**Project**:
An identifier for the dataset a plate belongs to.
Projects may come from the Cell Painting Gallery, where the project is the gallery's dataset ID (e.g., `cpg0016`), or from elsewhere, with any identifier.

**Batch**:
A set of plates from one project that were processed and imaged together.

**Plate**:
A multi-well plate of cells that was imaged; the unit of input to the pipeline.

**Platemap**:
The per-well metadata table (cell type, treatment, and so on) for a plate layout; several plates may share one platemap.

**Unmatched well**:
A well that has profiles but no row in its plate's platemap; its profiles cannot be annotated and are dropped.
_Avoid_: missing well, unannotated well

**Sample sheet**:
The input table listing the plates to process, with one row per plate.
Despite the name, each row is a plate, not a biological sample.
Either "sample sheet" or "samplesheet" is acceptable (the nf-core template uses `samplesheet` in files, parameters, and code); prefer two words in prose.

### Experimental design

**Cell type**:
The cells grown in a well, as recorded in a platemap column whose name varies by project (e.g., `cell_line` or `cell_type`).
Currently each cell type is a single cell line, so the two are treated as equivalent.
_Avoid_: cell line (when referring to the platemap value)

**Cell line**:
A named, cultured line of cells (e.g., A673) and its descriptive attributes, such as cancer type, sex, and age at diagnosis.
A platemap's cell type value refers to a cell line.

**Treatment**:
What was applied to a well, as recorded in a platemap column whose name varies by project (e.g., `treatment` or `broad_sample`), including test compounds, DMSO, and no treatment at all.
_Avoid_: compound, drug, condition (when referring to the treatment value in general)

**Compound library**:
A collection of test compounds, with annotations such as mechanism of action and target, from which a screen draws its treatments (e.g., REPO1).
A compound from the library becomes a treatment when it is applied to a well.

**Control**:
A treatment used as a baseline for comparison with other treatments, such as DMSO or no treatment.

### Profiles

**Feature**:
A single morphological measurement, such as the mean DNA intensity in the nucleus; one column of a profile.
Feature names follow CellProfiler's naming (e.g., `Nuclei_Intensity_MeanIntensity_DNA`), and metadata columns (prefixed `Metadata_`) are not features.
_Avoid_: measurement, variable (when referring to a feature column)

**Feature selection**:
Choosing which features to keep for a comparison (or, for groupings without a comparison column, for the groupings that share a grouping column), removing those that are uninformative, redundant, or unreliable.

**Profile**:
A vector of morphological feature values describing one cell or one well.
_Avoid_: sample, observation (when referring to a single cell or well's feature values)

**Imaging channel**:
One stain or imaging mode captured for each image (e.g., DNA, ER, RNA, AGP, Mito, or brightfield), as named in CellProfiler feature names.
"Channel" on its own refers to a Nextflow channel, not an imaging channel.
_Avoid_: fluorescence channel, stain (when referring to the channel)

**Channel group**:
The features whose names refer to the same set of imaging channels (e.g., all features measured only in DNA, or all features correlating DNA with ER).
Features that refer to no imaging channel, such as shape features, form their own channel group.

**Aggregate level**:
Whether profiles describe individual cells (`cell`) or whole wells (`well`); per-well profiles are aggregated from the per-cell profiles in each well.
"Per-cell", "per-well", and "well summary" are acceptable descriptions of the two levels.
_Avoid_: aggregation level, level (on its own), data type

**Plate normalization**:
Normalizing each plate's profiles, separately for each aggregate level, to that plate's reference profiles (all of its profiles by default), so that features are on a comparable scale across plates.
_Avoid_: normalization (on its own, when reference normalization could be meant)

### Quality control

**Edge well**:
A well in the outermost row or column of its plate.

**Outlier condition**:
A named set of feature z-score thresholds; a cell that is beyond every threshold in the set is an outlier and is removed before analysis.
_Avoid_: condition (on its own), filter

### Partitions

**Partition**:
The profiles from one plate at one aggregate level that share one combination of partition-column values.

**Partition columns**:
The platemap columns that any grouping uses to select or divide profiles, such as `Metadata_treatment`.

**Partition key**:
The combination of partition-column values (plus project) that identifies which partitions belong together across plates.
_Avoid_: condition, combo, condition combo

### Analysis groups

**Grouping**:
A named rule in the analysis groups file that defines how profiles are divided into analysis groups (e.g., `moa_grouping`).
"Grouping entry" is an acceptable term when referring to how a grouping is written in the analysis groups file.
_Avoid_: grouping criteria

**Analysis group**:
A set of profiles that are analyzed together, produced by a grouping (e.g., `kinase_inhibitor` from `moa_grouping`).
Analysis groups only shape display results (embeddings, clustering, and consensus similarity): features are selected once for all groupings in a project that share a comparison (or, without a comparison column, an aggregate level and grouping column), and which wells are scored together is decided by the comparison set.
"Group" is an acceptable shorthand.

**Subgroup**:
The profiles that share one combination of values of a grouping's subgroup columns, or one named set of values of its single subgroup column.
The grouping is applied separately within each subgroup, so every analysis group belongs to one subgroup.
Subgroups only divide a grouping's analysis groups; they never change which wells are scored together, or how features are selected or wells scored.

**Group tag**:
The string that names an analysis group and its output files, made from the aggregate level, the grouping name, and the grouping and subgroup column values that identify the group (e.g., `cell__moa_by_cell_line__treatment=kinase_inhibitor__cell_type=lineA`).

### Comparisons and consensus similarity

**Comparison column**:
The platemap column whose values are compared within each comparison set (e.g., `treatment` to compare treatments within one cell type, or `cell_type` to compare cell types within one treatment).
Per-well profiles that share a value are replicates of one test condition.
It is set per grouping, and a grouping without one has no comparisons.
_Avoid_: consensus column, replicate column (a platemap may have a replicate number column)

**Comparison**:
The comparison column, comparison reference, and grouping column that groupings in a project share, and the comparison sets they produce (e.g., treatments against DMSO within each cell type).
Features are selected once per comparison, so a test condition's profiles are comparable across its comparison sets.
Comparing in the other direction (cell types against their DMSO wells within each treatment) is a different comparison.

**Comparison set**:
The test conditions of a comparison that are scored together: those within one value of the grouping column, or within one named group of its values, which are pooled (e.g., cell types `lineA` and `lineB` pooled as `neural`).
Groupings in the same comparison share a comparison set when it has the same name and definition, and it holds every test condition that any of them includes; filters and excluded values change which test conditions it holds, but subgroups never do.
A grouping with a comparison column but no grouping column has one comparison set per project.
_Avoid_: scoring set, activity set

**Test condition**:
One value of the comparison column within a comparison set (e.g., treatment `drugA` among the treatments compared within cell type `lineA`, or cell type `lineA` among the cell types compared within treatment `drugA`).
In a pooled comparison set, a test condition holds its wells from every pooled value (e.g., `drugA` in both `lineA` and `lineB`).
A test condition belongs to its comparison set rather than to any one analysis group, so every analysis group that includes it shares its profiles and results.
Comparison reference wells are never part of a test condition: when comparing treatments, DMSO is not a test condition, and when comparing cell types within `drugA`, the DMSO wells of `lineA` are not part of the `lineA` test condition.
_Avoid_: comparison value, compared item, item, condition (on its own)

**Annotation column**:
A platemap column carried into the outputs for each test condition to describe it (e.g., mechanism of action, or a cell line's cancer type), without affecting which wells are compared or how they are scored.

**Comparison reference**:
The wells that the test conditions of a comparison set are measured against, chosen by their values in a single platemap column (usually a control such as DMSO in the `treatment` column).
A grouping sets it with `reference_values` (and `reference_column`, which defaults to the comparison column), and only together with a comparison column.
_Avoid_: consensus reference, baseline, negative control (when referring to the wells chosen for this purpose)

**Reference normalization**:
Normalizing a comparison's per-well profiles to its comparison reference wells, separately for each plate, so that each well describes a change from the reference on its own plate.
Within each plate, each well is normalized to the reference wells that share its raw values in the grouping and comparison columns, other than the reference column, so each cell type is normalized to its own reference wells, even in a pooled comparison set.
It is applied on top of plate normalization and only to comparisons with a comparison reference.
_Avoid_: renormalization, DMSO normalization, centering (when referring to this step)

**Consensus profile**:
A single profile summarizing all the per-well profiles of one test condition, pooled across every plate and batch in its comparison set.
Consensus profiles are built only from per-well profiles, never span projects, and never include reference wells.
When the comparison set has a comparison reference, consensus profiles are built from reference-normalized profiles, so they describe a change from the reference; without one, they are built from the plate-normalized profiles as they are.
In a pooled comparison set, a consensus profile pools the test condition's wells from every pooled value (e.g., every cell type), even if its effects differ between them.
_Avoid_: signature, level 5 profile, treatment profile

**Consensus similarity**:
The pairwise similarity between the consensus profiles of the test conditions in one analysis group.

**Phenotypic activity**:
Whether the per-well profiles of one test condition are more similar to each other than to the comparison reference wells, scored by mean average precision (mAP) within its comparison set.
Profiles are compared across plates, but only with others of the same cell type (more generally, the same raw values in the grouping and comparison columns, other than the reference column), and the score covers all of the test condition's profiles.
In a pooled comparison set, it therefore measures how reproducible a test condition is within each cell type, not whether its effect is shared across them.
A test condition is called as **active** when its mAP is significant after correcting for the number of test conditions in its comparison set.
It is defined only for comparison sets with a comparison reference.
_Avoid_: activity score, hit (when referring to a test condition called as active)
