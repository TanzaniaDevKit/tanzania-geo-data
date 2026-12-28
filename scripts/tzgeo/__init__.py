"""Build tooling for the TanzaniaGeo canonical dataset.

Standard library only. The pipeline is:

    data/source/*.csv  (immutable, checksum-pinned)
        -> data/corrections/corrections.json  (explicit record-level decisions)
        -> data/registry/ids.csv              (frozen identifiers)
        -> data/generated/*                   (canonical output)
"""
