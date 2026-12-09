# AlexsLemonade/morphport: Changelog

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/)
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## v0.1.1dev - [unreleased<!-- TODO nf-core: replace with date on release -->]

### `Added`

- `HIERARCHICAL_CLUSTERING_FEATURES`: clusters the selected features within each analysis group, using all the feature-selected profiles in the group.
  Outputs are written to `hierarchical_clustering/` as `clustering_features_linkage_*.parquet`, `clustering_features_leaves_*.parquet`, and `clustering_features_summary_*.json`.
  The linkage method and distance metric are set with the new `--clustering_features_linkage_method` and `--clustering_features_distance_metric` parameters.
- `PYCYTOMINER_REFERENCE_NORMALIZE`: normalizes the per-well profiles of analysis groups with a `comparison_column` and `reference_values` to their reference wells, separately for each plate.
  Outputs are written to `reference_normalization/` as `reference_normalized_features_*.txt` and `reference_normalization_summary_*.json`.
  The method is set with the new `--pycytominer_reference_normalize_method` parameter.
- `PHENOTYPIC_ACTIVITY`: scores the phenotypic activity of each test condition in those groups with mean average precision (mAP) from copairs, on the reference-normalized profiles.
  Outputs are written to `phenotypic_activity/` as `phenotypic_activity_*.parquet` and `phenotypic_activity_summary_*.json`.
  Scoring is set with the new `--phenotypic_activity_distance_metric`, `--phenotypic_activity_null`, `--phenotypic_activity_null_size`, `--phenotypic_activity_fdr_threshold`, and `--consensus_min_wells` parameters.
- An optional `plate_size` samplesheet column (`96`, `384`, or `1536`; 384 if blank) sets the size of each plate, which is used to identify edge wells.
  `COSMICQC_FILTER` fails if a plate has a well that does not fit a plate of its size.

### `Changed`

- `COSMICQC_FILTER` no longer infers the plate size from the wells present when removing edge wells; it uses the new `plate_size` samplesheet column.
  A 96-well plate with no `plate_size` is now treated as a 384-well plate, so only its first row and column are removed; a warning is written when every well on such a plate would fit a smaller plate.
  `edge_filtering.plate_size` in the coSMicQC summary now always holds the plate size, including when edge wells are not removed.
- `HIERARCHICAL_CLUSTERING` is renamed to `HIERARCHICAL_CLUSTERING_PROFILES`, and its outputs are renamed to `clustering_profiles_linkage_*.parquet`, `clustering_profiles_leaves_*.parquet`, and `clustering_profiles_summary_*.json`, to distinguish them from the feature clustering outputs.
  The `n_samples` and `n_samples_zero_length` keys in the clustering summary files are renamed to `n_profiles` and `n_profiles_zero_length`.
- `--clustering_linkage_method` and `--clustering_distance_metric` are renamed to `--clustering_profiles_linkage_method` and `--clustering_profiles_distance_metric`.
- `HIERARCHICAL_CLUSTERING_PROFILES` now always uses Ward linkage via fastcluster's memory-saving `linkage_vector`, to support clustering large analysis groups of per-cell profiles.
  Profiles are clustered on their principal components by default; the new `--clustering_profiles_input features` option clusters on the selected features instead.
  `--clustering_profiles_linkage_method` is removed, and `--clustering_profiles_distance_metric` now accepts `cosine` (default), `correlation`, or `euclidean`.
  `--clustering_max_samples` is renamed to `--clustering_max_profiles`, and its default is raised from 5000 to 200000.
- `--embedding_max_nan_fraction` is renamed to `--profile_max_nan_fraction`, since it is shared by the embedding and clustering steps.
- `PARTITION_CONDITIONS` is renamed to `PARTITION_PROFILES`.
- `PYCYTOMINER_NORMALIZE` is renamed to `PYCYTOMINER_PLATE_NORMALIZE`, to distinguish plate normalization from reference normalization.
  Output file names are unchanged.
- `--pycytominer_normalize_method_cell` and `--pycytominer_normalize_method_well` are renamed to `--pycytominer_plate_normalize_method_cell` and `--pycytominer_plate_normalize_method_well`.
- `--pycytominer_normalize_samples` is renamed to `--pycytominer_plate_normalize_reference_profiles`.
- `--edge_well_filter` no longer accepts `both`, and its default is now `on` (edge wells removed), so the pipeline runs once per plate; to compare results with and without edge wells, run the pipeline twice.
  `true` and `false` are accepted as equivalents of `on` and `off`.
  Outputs are no longer nested in `edge_wells_included/` and `edge_wells_excluded/` directories.

### `Fixed`

### `Dependencies`

- Updated to nf-core template 4.2.1

### `Deprecated`

## v0.1.0 - [2026-10-27]

Initial release of `AlexsLemonade/morphport`, created with the [nf-core](https://nf-co.re/) template.

### `Added`

Implemented the core morphport workflow for downstream analysis of Cell Painting data, preparing single-cell imaging profiles for the PCCMA portal.
The pipeline takes per-plate CellProfiler outputs through conversion, quality control, aggregation, and analysis steps, including the following modules:

- `CYTOTABLE_CONVERT`: converts raw per-plate CellProfiler output to parquet.
- `PYCYTOMINER_ANNOTATE`: annotates cells with platemap metadata.
- `COSMICQC_FILTER`: applies coSMicQC quality filtering, with optional edge-well removal.
- `PYCYTOMINER_AGGREGATE`: aggregates cell-level profiles to well-level profiles.
- `PYCYTOMINER_NORMALIZE`: normalizes aggregated profiles.
- `PARTITION_CONDITIONS`: partitions profiles by experimental condition into Hive-style directories.
- `PYCYTOMINER_FEATURE_SELECT`: performs feature selection across configurable criteria.
- `COMPUTE_EMBEDDINGS`: computes PCA and UMAP embeddings.
- `HIERARCHICAL_CLUSTERING`: performs hierarchical clustering on the resulting embeddings.

Analyses performed after partitioning (feature selection, embeddings, clustering, etc.) are run on groups of experimental conditions defined by an analysis groups file (`--analysis_groups_file`); see `docs/analysis_groups_format.md`.
