# Semgrep kural testi: semgrep --test --config semgrep/custom/ semgrep/tests/
import os

from flask import Flask, jsonify

app = Flask(__name__)


@app.route("/debug")
def debug_info():
    # ruleid: custom-env-vars-exposure
    return jsonify(dict(os.environ))


@app.route("/health")
def health():
    # ok: custom-env-vars-exposure
    return jsonify({"region": os.environ.get("REGION", "unknown")})


def run_unsafe():
    # ruleid: custom-flask-debug-enabled
    app.run(host="127.0.0.1", debug=True)


def run_safe():
    # ok: custom-flask-debug-enabled
    app.run(debug=os.environ.get("DEBUG_MODE") == "true")
