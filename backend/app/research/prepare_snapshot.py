"""Local-only CLI for the frozen research cache. No final evaluation commands."""
import argparse
import json
from pathlib import Path

from ..config import settings
from ..data_engine import load_prices
from .dataset import prepare
from .policy import load_plan


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan",type=Path,required=True)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--git-revision",required=True)
    options=parser.parse_args()
    plan=load_plan(options.plan)
    raw,source,_=load_prices(settings.data_dir)
    metadata=json.loads((settings.data_dir/"processed"/"prices.metadata.json").read_text())
    path,manifest=prepare(raw,source,metadata["retrieved_at"],plan,options.root,options.git_revision)
    print(path)
    print(manifest.model_dump_json(indent=2))


if __name__=="__main__":
    main()
