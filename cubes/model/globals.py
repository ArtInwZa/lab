"""Load the dbt manifest and give the Jinja model files the dbt marts."""
import os
from pathlib import Path

from cube import TemplateContext
from cube_dbt import Dbt
from cube_dbt.model import Model

MANIFEST_PATH = Path(os.environ.get("DBT_MANIFEST_PATH", "/data/target/manifest.json"))

if not MANIFEST_PATH.exists():
    raise FileNotFoundError(
        f"dbt manifest not found at {MANIFEST_PATH}. Run dbt build in semantic_layer/ first."
    )

template = TemplateContext()
dbt = Dbt.from_file(str(MANIFEST_PATH)).filter(paths=["marts/"])


@template.function("dbt_models")
def dbt_models() -> list[Model]:
    return dbt.models
