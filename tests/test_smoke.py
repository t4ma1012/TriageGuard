import yaml


def test_configs_load():
    for name in ["data", "cost"]:
        with open(f"configs/{name}.yaml") as f:
            assert isinstance(yaml.safe_load(f), dict)
