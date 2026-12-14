PYTHON ?= python3
VENV_PYTHON = .venv/bin/python
CONFIG ?= config.txt

.DEFAULT_GOAL := install
.PHONY: install run debug clean lint lint-strict package

$(VENV_PYTHON):
	$(PYTHON) -m venv .venv

install: $(VENV_PYTHON)
	$(VENV_PYTHON) -m pip install flake8 mypy build "setuptools>=77"

run: $(VENV_PYTHON)
	$(VENV_PYTHON) a_maze_ing.py "$(CONFIG)"

debug: $(VENV_PYTHON)
	$(VENV_PYTHON) -m pdb a_maze_ing.py "$(CONFIG)"

clean:
	find . -path './.venv' -prune -o -name __pycache__ -type d -prune -exec rm -rf {} +
	rm -rf .mypy_cache .pytest_cache build dist mazegen.egg-info

lint:
	$(VENV_PYTHON) -m flake8 .
	$(VENV_PYTHON) -m mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

lint-strict:
	$(VENV_PYTHON) -m flake8 .
	$(VENV_PYTHON) -m mypy . --strict

package:
	$(VENV_PYTHON) -m build --wheel --no-isolation --outdir .
