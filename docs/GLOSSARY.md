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

**Experiment**:
All the plates listed in one sample sheet, whatever their projects, analyzed together with one feature selection.
One run of the pipeline processes one experiment.
_Avoid_: run, dataset, screen (when referring to the set of plates analyzed together)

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
Choosing which features to keep for an experiment, removing those that are uninformative, redundant, or unreliable.
Every display group of an experiment uses the same selected features.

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
Normalizing each plate's profiles, separately for each aggregate level, to that plate's normalization reference, so that features are on a comparable scale across plates.
It is the only normalization applied to an experiment's profiles.
"Normalization" on its own is an acceptable shorthand.

**Normalization reference**:
The profiles on each plate that plate normalization is fitted to, chosen by their values in a platemap column (e.g., the U2OS wells in the cell line atlas, or the DMSO wells in a compound screen); all of the plate's profiles by default.
It is set once per experiment and is separate from the mAP reference, though in a compound screen both are usually the DMSO wells.
_Avoid_: reference (on its own), control (when referring to the wells chosen for this purpose)

### Quality control

**Edge well**:
A well in the outermost row or column of its plate.

**Outlier condition**:
A named set of feature z-score thresholds; a cell that is beyond every threshold in the set is an outlier and is removed before analysis.
_Avoid_: condition (on its own), filter

### Test conditions and consensus similarity

**Test condition column**:
A platemap column whose values, together with those of any other test condition columns, identify the test conditions of an experiment (e.g., `treatment` in a compound screen, or `cell_type` in the cell line atlas).
An experiment may have several test condition columns (e.g., `treatment` and `dose`, so that each dose of a compound is its own test condition).
Test condition columns are set once per experiment, and an experiment without one has no test conditions, and so no consensus profiles or phenotypic activity scores.
_Avoid_: comparison column, consensus column, replicate column (a platemap may have a replicate number column)

**Test condition**:
One combination of test condition column values in an experiment (e.g., treatment `drugA`, or treatment `drugA` at dose `10`).
Per-well profiles that share a test condition are its replicates.
mAP reference wells are never part of a test condition: when comparing treatments, DMSO is not a test condition.
_Avoid_: comparison value, compared item, item, analysis unit, condition (on its own)

**mAP reference**:
The wells that the test conditions of an experiment are measured against when scoring phenotypic activity, chosen by their values in one of the test condition columns (usually a control such as DMSO in the `treatment` column).
It is optional and set once per experiment.
mAP reference wells are never a test condition, so they also have no consensus profile.
_Avoid_: comparison reference, consensus reference, baseline, negative control (when referring to the wells chosen for this purpose)

**Consensus profile**:
A single profile summarizing all the per-well profiles of one test condition, pooled across every plate and batch in the experiment.
Consensus profiles are built only from per-well profiles and never include mAP reference wells.
They are built from plate-normalized profiles, so they describe a change from the normalization reference.
_Avoid_: signature, level 5 profile, treatment profile

**Consensus similarity**:
The pairwise similarity between the consensus profiles of an experiment.
It is calculated once per experiment and does not depend on display groups; a display group that includes only some of a test condition's wells still shows the similarity calculated from all of them.

**Phenotypic activity**:
Whether the per-well profiles of one test condition are more similar to each other than to the mAP reference wells, scored by mean average precision (mAP) once per experiment.
Unless cell type is a test condition column, profiles are compared only with others of the same cell type.
The score covers all of the test condition's profiles.
A test condition is called as **active** when its mAP is significant after correcting for the number of test conditions in the experiment; the uncorrected p-value is kept so that the correction can be redone for any subset of test conditions.
It is defined only for experiments with a mAP reference.
_Avoid_: activity score, hit (when referring to a test condition called as active)

### Partitions

**Partition**:
The profiles from one plate at one aggregate level that share one combination of partition-column values.

**Partition columns**:
The platemap columns that any grouping uses to select or divide profiles, such as `Metadata_treatment`.

**Partition key**:
The combination of partition-column values (plus project) that identifies which partitions belong together across plates.
_Avoid_: condition, combo, condition combo

### Display groups

**Analysis groups file**:
The file that describes an experiment: its normalization reference, test condition columns, and mAP reference, and the groupings that divide it into display groups.

**Grouping**:
A named rule in the analysis groups file that defines how an experiment's profiles are divided into display groups (e.g., `moa_by_cell_line`).
A grouping may group by several platemap columns, giving one display group for each combination of its choices in those columns (e.g., each cell type with each named set of treatments).
"Grouping entry" is an acceptable term when referring to how a grouping is written in the analysis groups file.
_Avoid_: grouping criteria

**Display group**:
A subset of an experiment's profiles that is embedded, clustered, and shown together, produced by a grouping (e.g., the `kinase_inhibitor` treatments in cell type `lineA`, from `moa_by_cell_line`).
A display group only selects profiles: it never changes their feature values, the selected features, or any score calculated for the experiment.
"Group" is an acceptable shorthand.
_Avoid_: analysis group, subgroup

**Group tag**:
The string that names a display group and its output files, made from the aggregate level, the grouping name, and the column values that identify the group (e.g., `cell__moa_by_cell_line__treatment=kinase_inhibitor__cell_type=lineA`).
