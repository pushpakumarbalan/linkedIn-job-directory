import pytest

from pipeline.locations import parse


@pytest.mark.parametrize("locs,countries,remote", [
    (["San Francisco, CA"], ["US"], False),
    (["Berlin, DE"], ["DE"], False),
    (["Wilmington, DE"], ["US"], False),
    (["Remote - US"], ["US"], True),
    (["London, UK", "Paris"], ["FR", "GB"], False),
    (["Bengaluru, Karnataka, India"], ["IN"], False),
    (["Toronto, ON"], ["CA"], False),
    (["US, CA, Santa Clara"], ["US"], False),
    (["San Francisco, CA | New York City, NY"], ["US"], False),
    (["Anywhere"], [], True),
    (["Remote (EMEA)"], [], True),
    (["Singapore"], ["SG"], False),
    (["Zürich, Switzerland"], ["CH"], False),
    (["Kuwait City, Kuwait"], ["KW"], False),
    (["Washington DC"], ["US"], False),
    (["US CA - Remote"], ["US"], True),
    (["Australian Capital Territory"], ["AU"], False),
    (["Remote, Global"], [], True),
])
def test_parse(locs, countries, remote):
    assert parse(locs) == (countries, remote)
