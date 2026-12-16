process CYTOTABLE_CONVERT {
    tag "${meta.plate_id}"
    label 'process_medium'

    conda "${moduleDir}/environment.yml"
    container {
        workflow.containerEngine == 'singularity' && !task.ext.singularity_pull_docker_container
            ? 'oras://community.wave.seqera.io/library/python_ca-certificates_python-duckdb_pyarrow_pruned:2b80aba48f19e527'
            : 'community.wave.seqera.io/library/python_ca-certificates_python-duckdb_pyarrow_pruned:b2bf39bfd8e6bd95'
    }

    input:
    tuple val(meta), path(sqlite_file)

    output:
    tuple val(meta), path("${meta.plate_id}.parquet"), emit: parquet
    path "versions.yml", emit: versions, topic: versions

    script:
    template 'cytotable_convert.py'

    stub:
    """
    touch ${meta.plate_id}.parquet
    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        stub: x.y.z
    END_VERSIONS
    """
}
