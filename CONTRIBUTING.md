# Contributing

Run the unit suite from the checkout with Python 3.11 or newer.

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

For a model change, provide the upstream source, exact conversion and revision, selected file sizes, licenses, expected dependencies, and a smoke test result. Include hashes for files selected by a supported profile. For a hardware profile, report CPU or GPU, memory, OS, runtime, model revision, test workload and measured resource use. Label estimates and results separately.

Use synthetic fixtures. Keep personal paths, credentials, weights, recordings and generated outputs outside the tracked files. A recipe contribution should name its inputs, outputs and runtime, and explain how someone can reproduce its result.
