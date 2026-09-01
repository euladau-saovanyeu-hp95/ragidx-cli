# ragidx-cli

A small keyword index for local notes. Point it at a folder of markdown or
text files, build a SQLite index, and ask for the top-k notes that match a
query. No embeddings, no network calls, just tf-idf over stemmed words.

```sh
python -m ragidx build notes/ --db idx.db
python -m ragidx query "prompt bundles" --db idx.db -k 3
```

Add `--json` to the query command for machine readable output.

Tests run with `python -m unittest discover -s tests`.

Requires Python 3.10 or newer; everything else comes from the standard library.
