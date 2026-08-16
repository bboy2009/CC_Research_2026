"""Guard against production dependencies on prototype packages or data paths."""

from pathlib import Path


def test_production_has_no_prototype_dependencies() -> None:
    """Ensure production code does not reference any prototype namespace/path.

    The production application must remain isolated from historical prototype
    implementations such as:

        system_proto_1
        system_proto_2
        system_proto_3
        ...

    The test deliberately searches only the production source tree:

        src/medicine_dispenser/

    so the prototype packages themselves are not treated as violations.
    """

    repository_root = Path(__file__).resolve().parents[2]
    source_root = repository_root / "src" / "medicine_dispenser"

    assert source_root.exists(), f"Production source directory was not found: {source_root}"

    prohibited_values = (
        "system_proto_",
        "data/system_proto_",
    )

    violations: list[str] = []

    for path in source_root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")

        for prohibited_value in prohibited_values:
            if prohibited_value in text:
                relative_path = path.relative_to(repository_root)
                violations.append(
                    f"{relative_path}: contains prohibited reference {prohibited_value!r}"
                )

    assert not violations, (
        "Production code contains prohibited prototype references:\n"
        + "\n".join(f"- {violation}" for violation in violations)
    )
