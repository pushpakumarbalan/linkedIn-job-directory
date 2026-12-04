"""ATS adapters. Each module exposes:

    NAME                  the `ats` value used in data/companies.yaml
    fetch(slug)           -> list of normalized jobs (see pipeline.model.make_job)
    board_url(slug)       -> public careers-board URL for humans
    probe(slug)           -> (job_count, board_name or None, [sample description texts]);
                             raises FetchError(404) when the board doesn't exist
    DISCOVERABLE          whether discovery may guess slugs for this ATS
"""

from __future__ import annotations

from . import ashby, greenhouse, lever, recruitee, smartrecruiters, workable, workday

ADAPTERS = {m.NAME: m for m in (greenhouse, lever, ashby, workable, smartrecruiters, recruitee, workday)}


def get(name: str):
    try:
        return ADAPTERS[name]
    except KeyError:
        raise ValueError(f"unknown ats {name!r}; expected one of {sorted(ADAPTERS)}") from None
