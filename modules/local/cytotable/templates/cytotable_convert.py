#!/usr/bin/env python3
"""
Nextflow template script to convert a CellProfiler SQLite database to Parquet format using the cytotable library.
It is designed to be run as part of a Nextflow workflow, with parameters passed in from the workflow.

The cytotable_preset value 'auto' has CytoTable infer how to join the image and compartment tables from the data,
rather than use the join defined by a named preset; any other value is passed to CytoTable as a preset name.

Downstream steps identify cells by Metadata_Plate, Metadata_Well, Metadata_ImageNumber, and Metadata_ObjectNumber.
With 'auto', the plate and well columns are listed as identifying columns so that CytoTable writes them with those names
(as the cellprofiler_sqlite_cpg0016_jump preset does) and not as Image_Metadata_Plate and Image_Metadata_Well.
"""

import logging
import os
import sys
import tempfile
from importlib.metadata import version

import pyarrow
from parsl import Config
from parsl.executors import HighThroughputExecutor


def write_versions(task_process: str):
    with open("versions.yml", "w") as f:
        f.write(f'"{task_process}":\\n')
        f.write(f"    python: {sys.version.split()[0]}\\n")
        f.write(f"    cytotable: {version('cytotable')}\\n")
        f.write(f"    duckdb: {version('duckdb')}\\n")
        f.write(f"    pyarrow: {version('pyarrow')}\\n")


# Tables read from the SQLite file when the joins are inferred (cytotable_preset 'auto').
# Table names are matched without regard to case, with or without a prefix (e.g. Cells or Per_Cells);
# compartments with no table in the file are skipped.
AUTO_METADATA_TABLES = ["image"]
AUTO_COMPARTMENT_TABLES = ["cells", "cytoplasm", "nuclei"]

# Source columns that CytoTable renames with the Metadata_ prefix (e.g. Metadata_ImageNumber, Metadata_ObjectNumber)
# when the joins are inferred. Other columns get the prefix of their table instead (e.g. Image_Metadata_Site).
# These are CytoTable's defaults, plus Metadata_Plate and Metadata_Well, which are kept as named.
AUTO_IDENTIFYING_COLUMNS = [
    "ImageNumber",
    "ObjectNumber",
    "TableNumber",
    "Metadata_Plate",
    "Metadata_Well",
    "Parent_Cells",
    "Parent_Cytoplasm",
    "Parent_Nuclei",
]


def build_convert_args(cytotable_preset: str) -> dict:
    """
    Build the cytotable.convert() arguments that define the tables to read and how to join them.
    'auto' infers the joins from the data; any other value is used as a CytoTable preset name.
    """
    if cytotable_preset == "auto":
        return {
            "preset": None,
            "joins": "infer",
            "metadata": AUTO_METADATA_TABLES,
            "compartments": AUTO_COMPARTMENT_TABLES,
            "identifying_columns": AUTO_IDENTIFYING_COLUMNS,
        }
    return {"preset": cytotable_preset}


def main():
    # capture input variables from the Nextflow workflow
    sqlite_file = "${sqlite_file}"
    plate_id = "${meta.plate_id}"
    cytotable_preset = "${meta.cytotable_preset}"
    task_cpus = int("${task.cpus}")
    task_process = "${task.process}"

    # Set multiprocessing and thread allocation

    parsl_workers = task_cpus
    # allow 2 duckdb and pyarrow threads per worker
    # this seems to work reasonably well to match CPU usage to the allocated cpus, at least in local testing
    subprocess_threads = 2
    pyarrow.set_cpu_count(subprocess_threads)
    pyarrow.set_io_thread_count(subprocess_threads)
    os.environ["CYTOTABLE_MAX_THREADS"] = str(subprocess_threads)

    # containers can be run as a numeric uid with no /etc/passwd entry
    # (e.g. via a docker run option mapping to the host uid/gid), which makes
    # getpass.getuser() fail and crashes parsl's DataFlowKernel init
    os.environ.setdefault("USER", "nextflow")
    # duckdb uses HOME for its config/extensions directory; the container
    # image sets HOME to "/", which isn't writable by an unmapped uid, so
    # fall back to a writable directory in that case
    if not os.access(os.environ.get("HOME", "/"), os.W_OK):
        os.environ["HOME"] = tempfile.gettempdir()

    # import after environment variable is set to ensure cytotable picks up the correct thread count
    import cytotable  # noqa: E402

    # report the inferred joins (base table, joined tables, and matched rows) in the task log;
    # the handler is added to the cytotable logger only, as a root handler would also print parsl's debug messages
    cytotable_logger = logging.getLogger("cytotable")
    cytotable_logger.setLevel(logging.INFO)
    cytotable_logger.addHandler(logging.StreamHandler())

    convert_args = build_convert_args(cytotable_preset=cytotable_preset)

    with tempfile.TemporaryDirectory() as parsl_run_dir:
        cytotable.convert(
            source_path=sqlite_file,
            dest_path=f"{plate_id}.parquet",
            dest_datatype="parquet",
            chunk_size=100_000,
            parsl_config=Config(
                executors=[HighThroughputExecutor(max_workers_per_node=parsl_workers)],
                run_dir=parsl_run_dir,
            ),
            **convert_args,
        )

    write_versions(task_process)


if __name__ == "__main__":
    main()
