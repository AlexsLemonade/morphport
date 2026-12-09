# Full-size test data

This directory holds the samplesheet, platemaps, and analysis groups for the `test_full` profile, which runs the pipeline on real Pediatric Cancer Cell Morphology Atlas (PCCMA) pilot data from the Cell Painting Gallery (`s3://cellpainting-gallery/cpg0041-pccma/alexslemonade/`).
The profiles are read from the gallery, starting from the converted parquet files (`cytotable_preset: skip`), about 9.4 GB in all.
Reading from the gallery requires AWS credentials or anonymous S3 access (see `docs/usage.md`).

## Plates

| Batch            | Layout          | Condition     | Cell lines                         | Plates (24, 48, 72 h)                    |
| ---------------- | --------------- | ------------- | ---------------------------------- | ---------------------------------------- |
| `Round3_Plate6`  | `Assay_Plate6`  | `synthemax`   | `CHLA-186`, `CHLA-210`, `U2-OS`    | `BR00147001`, `BR00147002`, `BR00147003` |
| `Round4_Plate12` | `Assay_Plate12` | `laminin_PFA` | `PBT-05FH-TC`, `ATRT-310`, `U2-OS` | `BR00148751`, `BR00148752`, `BR00148753` |

These are the smallest plates in the pilot data.
Each cell line is seeded at five densities (1000 to 12000 cells per well), with 4 wells per cell line and density, in rows C to H and columns 3 to 12.

## Platemaps

The three plates of each batch share one layout, and the gallery platemaps do not record which plate is which time point.
The platemaps in `platemaps/` are copies of the gallery platemaps for each plate, with a `time_point` column (24, 48, or 72 hours) added from [`Barcode_platemap_pilot_data.csv`](https://github.com/WayScience/pedcp90/blob/c2a042b369a1f614e5dabb7a1d4309f5ad77c133/0.download_data/metadata/platemaps/Barcode_platemap_pilot_data.csv) in the WayScience/pedcp90 repository.
The samplesheet points to them with `platemap_file`; the paths are relative to the repository root, so launch the pipeline from there.

## Files

- `samplesheet.csv`: samplesheet for the six plates
- `platemaps/`: one platemap per plate, with `time_point`
- `analysis_groups.yml`: analysis groups: at each time point, all cell lines together (shown by seeding density) at both aggregate levels, and each cell line compared with `U2-OS` at the well level
