#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
Generate the small CellProfiler-style SQLite fixtures for the CytoTable convert module tests.

Writes these files to the directory containing this script, replacing any existing copies.

Both plates have 6 images (2 sites in each of wells A01, A02, and B01) with 3, 4, 5, 3, 4, and 5 cells,
so 24 cells in all. Tables and key columns are named as in Cell Painting Gallery SQLite files
(written by cytominer-database): an Image table keyed by TableNumber and ImageNumber, and compartment tables
keyed by TableNumber, ImageNumber, and ObjectNumber.

- plate_three_compartments.sqlite: Image, Cells, Nuclei, and Cytoplasm tables.
  Each cytoplasm's parent cell has the same object number, but its parent nucleus is numbered in reverse
  (cytoplasm 1 belongs to the last nucleus in the image), so a join on object number alone gives the wrong nucleus.
  The Image table has the Metadata_Row column that the cellprofiler_sqlite_cpg0016_jump preset selects.
- plate_cells_only.sqlite: Image and Cells tables only, as written by pipelines that measure a single compartment.

Feature values are calculated from the image and object numbers so tests can check that the joins are right:

- Cells_AreaShape_Area = 100 * ImageNumber + ObjectNumber
- Nuclei_AreaShape_Area = 1000 * ImageNumber + ObjectNumber
- Cytoplasm_AreaShape_Area = 10000 * ImageNumber + ObjectNumber

Usage (from the repository root):

    uv run modules/local/cytotable/tests/fixtures/generate_fixtures.py
"""

import pathlib
import sqlite3

FIXTURE_DIR = pathlib.Path(__file__).parent
PLATE = "plate_001"
WELLS = ["A01", "A02", "B01"]
SITES = [1, 2]
# number of cells in each image, in image order
CELLS_PER_IMAGE = [3, 4, 5, 3, 4, 5]


def create_image_table(con: sqlite3.Connection) -> None:
    con.execute(
        """
        CREATE TABLE Image (
            TableNumber TEXT,
            ImageNumber INTEGER,
            Metadata_Plate TEXT,
            Metadata_Well TEXT,
            Metadata_Site INTEGER,
            Metadata_Row TEXT,
            Image_FileName_OrigDNA TEXT,
            Image_Count_Cells INTEGER
        )
        """
    )


def create_parent_compartment_table(con: sqlite3.Connection, compartment: str) -> None:
    """Create a table for a compartment with no parent objects (Cells or Nuclei)."""
    con.execute(
        f"""
        CREATE TABLE {compartment} (
            TableNumber TEXT,
            ImageNumber INTEGER,
            ObjectNumber INTEGER,
            {compartment}_Number_Object_Number INTEGER,
            {compartment}_AreaShape_Area REAL
        )
        """
    )


def create_cytoplasm_table(con: sqlite3.Connection) -> None:
    con.execute(
        """
        CREATE TABLE Cytoplasm (
            TableNumber TEXT,
            ImageNumber INTEGER,
            ObjectNumber INTEGER,
            Cytoplasm_Number_Object_Number INTEGER,
            Cytoplasm_Parent_Cells INTEGER,
            Cytoplasm_Parent_Nuclei INTEGER,
            Cytoplasm_AreaShape_Area REAL
        )
        """
    )


def write_plate(path: pathlib.Path, with_nuclei_and_cytoplasm: bool) -> None:
    """Write a plate to a new SQLite file, with or without the Nuclei and Cytoplasm tables."""
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    create_image_table(con)
    create_parent_compartment_table(con, compartment="Cells")
    if with_nuclei_and_cytoplasm:
        create_parent_compartment_table(con, compartment="Nuclei")
        create_cytoplasm_table(con)

    image_number = 0
    for well in WELLS:
        for site in SITES:
            image_number += 1
            # CellProfiler table numbers are hashes; any text unique to the image will do
            table_number = f"table{image_number:04d}"
            n_cells = CELLS_PER_IMAGE[image_number - 1]
            con.execute(
                "INSERT INTO Image VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    table_number,
                    image_number,
                    PLATE,
                    well,
                    site,
                    well[0],
                    f"{well}_s{site}_DNA.tiff",
                    n_cells,
                ),
            )
            for object_number in range(1, n_cells + 1):
                keys = (table_number, image_number, object_number)
                con.execute(
                    "INSERT INTO Cells VALUES (?, ?, ?, ?, ?)",
                    keys + (object_number, float(100 * image_number + object_number)),
                )
                if not with_nuclei_and_cytoplasm:
                    continue
                con.execute(
                    "INSERT INTO Nuclei VALUES (?, ?, ?, ?, ?)",
                    keys + (object_number, float(1000 * image_number + object_number)),
                )
                # the parent nucleus is numbered in reverse within the image
                parent_nucleus = n_cells + 1 - object_number
                con.execute(
                    "INSERT INTO Cytoplasm VALUES (?, ?, ?, ?, ?, ?, ?)",
                    keys
                    + (
                        object_number,
                        object_number,
                        parent_nucleus,
                        float(10000 * image_number + object_number),
                    ),
                )
    con.commit()
    con.close()


def main():
    write_plate(
        FIXTURE_DIR / "plate_three_compartments.sqlite", with_nuclei_and_cytoplasm=True
    )
    write_plate(
        FIXTURE_DIR / "plate_cells_only.sqlite", with_nuclei_and_cytoplasm=False
    )


if __name__ == "__main__":
    main()
