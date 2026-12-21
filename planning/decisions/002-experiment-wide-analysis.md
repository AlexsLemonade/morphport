# Analysis is experiment-wide; groups only select profiles for display

Supersedes Decision-001.

Analysis groups used to carry their own feature selection, reference normalization, and comparison settings, so the same cell type and treatment could get different features and a different mAP depending on which group it was viewed in.
We therefore treat all the plates from one sample sheet as an experiment and do everything that determines values once per experiment:
each plate is normalized once, to the experiment's normalization reference;
features are selected once;
and phenotypic activity (mAP) and consensus profiles are calculated once, from test condition columns and an mAP reference set for the experiment.

Groupings produce display groups, which only select the profiles that are embedded and clustered together and never change features, feature values, or scores.

The experiment settings and the groupings both live in the analysis groups file (see `docs/analysis_groups_format.md`).

## Considered options

- **Feature selection and comparisons per grouping** (the earlier design, and the comparison sets proposal in #141): each view can use the features that best separate its own members, but values differ between views of the same wells, and every grouping needs its own comparison and reference settings.
- **Keeping a second, reference normalization** (Decision-001): it is fitted per plate, so for affine methods, on plates with a single cell type, it gives the same values as normalizing the plate to those wells in the first place.
  A single normalization with a configurable reference is simpler, and matches the Way Lab screen pipeline, which normalizes each plate to its DMSO wells or the plate average before feature selection.
  For the atlas, we could also update this to normalize to the U2OS cell lines, which are the same across all plates, and then use those values for feature selection.
- **Separate feature selection for per-cell and per-well profiles** (as the Way Lab pipelines do): deferred.
  Currently, we will do feature selection at the well level and use those features for both cell and well profiles.
  Selecting across every cell in an experiment needs statistics accumulated across plates, which `pycytominer.feature_select` does not provide without loading every cell into memory, which may be infeasible.
- **Experiment settings as pipeline parameters**: rejected in favor of an `experiment` section in the analysis groups file, so that one file describes the analysis choices without requiring multiple separate config files.

## Consequences

- The feature list comes from the experiment's per-well profiles and is applied to both aggregate levels.
  It stays tied to the aggregate level internally so a per-cell selection can be added later.
- Feature selection, embeddings, and clustering all use profiles normalized to the normalization reference; in a screen normalized to DMSO, every output describes a change from DMSO.
- The normalization reference and the mAP reference are separate settings.
  They are usually the same wells in a screen, but the atlas can be normalized to U2OS wells with no mAP reference at all.
  If they differ, mAP is calculated on profiles scaled to the normalization reference.
- Reference normalization fitted each cell type on a plate to its own reference wells, but plate normalization pools the reference wells of every cell type on the plate.
  Plate normalization will need to split by cell type before screens with several cell types on one plate are supported.
- The mAP table is written once per experiment, with p-values corrected across all of the experiment's test conditions and the resulting active calls.
  The uncorrected p-values are kept so the correction can be redone downstream for any subset.
- Values that are the same in every view (mAP, consensus profiles, pairwise consensus similarity) are written once per experiment and subset by the portal; only embeddings and clustering are written per display group.
- Experiments may span projects; a project is only a label for where a plate came from.
- There is no way to give one display group its own feature selection.
- Outputs split by channel group or compartment (#152) and time point handling (#154) are not covered; they would repeat a display group's embeddings and clustering on subsets of the experiment's features, without a new feature selection.
