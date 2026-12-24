from pathlib import Path
import yaml


BASE_DIR = Path(__file__).resolve().parent


def load_yaml_file(file_name):
    file_path = BASE_DIR / file_name

    if not file_path.exists():
        raise FileNotFoundError(f"Semantic file not found: {file_path}")

    with file_path.open("r", encoding="utf-8-sig") as file:
        data = yaml.safe_load(file)

    if not isinstance(data, dict):
        raise ValueError(f"Invalid YAML structure in {file_name}")

    return data


def load_semantic_config():
    metrics = load_yaml_file("metrics.yaml")
    dimensions = load_yaml_file("dimensions.yaml")
    schema = load_yaml_file("schema.yaml")

    if "metrics" not in metrics:
        raise ValueError("Missing metrics section")

    if "dimensions" not in dimensions:
        raise ValueError("Missing dimensions section")

    if "schema" not in schema:
        raise ValueError("Missing schema section")

    return {
        "metrics": metrics["metrics"],
        "dimensions": dimensions["dimensions"],
        "schema": schema["schema"]
    }
