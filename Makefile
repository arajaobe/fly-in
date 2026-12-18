VENV = env..
PYTHON = $(VENV)/bin/python3
PIP = $(VENV)/bin/pip
STAMP = $(VENV)/.installed
MAP = maps/easy/01_linear_path.txt
MYPY_FLAGS = --warn-return-any --warn-unused-ignores \
	--ignore-missing-imports --disallow-untyped-defs \
	--check-untyped-defs

install: $(STAMP)

$(STAMP): requirements.txt
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt
	touch $(STAMP)

run: $(STAMP)
	$(PYTHON) fly_in.py $(MAP)

debug: $(STAMP)
	$(PYTHON) -m pdb fly_in.py $(MAP)

lint: $(STAMP)
	$(PYTHON) -m flake8 .
	$(PYTHON) -m mypy . $(MYPY_FLAGS)

lint-strict: $(STAMP)
	$(PYTHON) -m flake8 .
	$(PYTHON) -m mypy . --strict

clean:
	rm -rf $(VENV)
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +

.PHONY: install run debug lint lint-strict clean
