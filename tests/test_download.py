from collector.download import MAST_DOWNLOAD_BASE


def test_mast_download_base_url():
    assert "mast.stsci.edu" in MAST_DOWNLOAD_BASE
    assert MAST_DOWNLOAD_BASE.startswith("https://")
