PYTHON ?= python3
CONFIG ?= config.txt

.PHONY: install run debug clean lint lint-strict package

install:
	$(PYTHON) -m pip install flake8 mypy build "setuptools>=77"

run:
	$(PYTHON) a_maze_ing.py "$(CONFIG)"

debug:
	$(PYTHON) -m pdb a_maze_ing.py "$(CONFIG)"

clean:
	find . -path './.venv' -prune -o -name __pycache__ -type d -prune -exec rm -rf {} +
	rm -rf .mypy_cache .pytest_cache build dist mazegen.egg-info

lint:
	$(PYTHON) -m flake8 .
	$(PYTHON) -m mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

lint-strict:
	$(PYTHON) -m flake8 .
	$(PYTHON) -m mypy . --strict

package:
	$(PYTHON) -m build --wheel --no-isolation --outdir .
