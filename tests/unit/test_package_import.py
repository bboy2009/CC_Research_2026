"""Package-level smoke tests."""


def test_package_import() -> None:
    import medicine_dispenser

    assert medicine_dispenser.__version__ == "0.1.0"
