# ML status

Python 3.12 and `requirements.txt` define the initial reproducible environment.
Only candidate-configuration checks exist. Feature extraction (T20/T21), training
(T27), inference (T28), and evaluation (T31–T34) are not implemented. There are
no trained models or datasets. See [the protocol](../docs/experiment-protocol.md).

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r ml/requirements.txt
.venv/bin/python -m pytest ml/tests -q
```

The compiler's fixed mode will remain independent of Python/model artifacts.
Training artifacts must record feature schema, ordered feature names, LLVM and
candidate configuration hashes, split IDs, random seed, dependency versions,
training command, and model version. Only trusted locally produced model files
may be loaded; pickle/joblib artifacts can execute code.
