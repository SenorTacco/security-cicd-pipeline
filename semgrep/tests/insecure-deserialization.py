# Semgrep kural testi: semgrep --test --config semgrep/custom/ semgrep/tests/
import json
import marshal
import pickle

import yaml


def unsafe(blob, text, path):
    # ruleid: custom-insecure-deserialization
    pickle.loads(blob)
    with open(path, "rb") as fh:
        # ruleid: custom-insecure-deserialization
        pickle.load(fh)
    # ruleid: custom-insecure-deserialization
    marshal.loads(blob)
    # ruleid: custom-insecure-deserialization
    yaml.load(text)
    # ruleid: custom-insecure-deserialization
    yaml.load(text, Loader=yaml.Loader)
    # ruleid: custom-insecure-deserialization
    yaml.unsafe_load(text)


def safe(text):
    # ok: custom-insecure-deserialization
    json.loads(text)
    # ok: custom-insecure-deserialization
    yaml.safe_load(text)
    # ok: custom-insecure-deserialization
    yaml.load(text, Loader=yaml.SafeLoader)
