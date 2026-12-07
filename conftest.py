"""Keep pytest out of data/raw/, the git-ignored folder where private results live (data/raw/local/,
data/raw/hazel/). A helper named test_*.py left beside results was collected there and failed the gate
(AGENTS.md, F25), and a file that only one machine has could change what the gate reports on that machine.
tests/test_collection_scope.py checks that this works."""

collect_ignore_glob = ["data/raw/*"]
