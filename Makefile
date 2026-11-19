# vix-rule-after-the-paper: `make reproduce` builds a local venv on first use, downloads the data, then runs every number and chart.
VENV   ?= .venv
DOCKER ?= docker
PYTHON ?= python3.12

ifdef IN_DOCKER
PY    := python
STAMP :=
else
PY    := $(VENV)/bin/python
STAMP := $(VENV)/.installed
endif

.PHONY: reproduce data docker clean

reproduce: $(STAMP)
	@$(PY) study.py

# Download the data again (FRED revises now and then; the Ken French library is rebuilt monthly) and update data.sha256
data: $(STAMP)
	@$(PY) data.py --refresh

$(VENV)/.installed: requirements.txt
	$(PYTHON) -m venv $(VENV)
	$(VENV)/bin/pip install -q --disable-pip-version-check -r requirements.txt
	@touch $@

# Run `make reproduce` in a clean container: no local Python needed. DOCKER=podman works too.
docker:
	$(DOCKER) build -t vix-rule-after-the-paper .
	$(DOCKER) run --rm -v "$$PWD/results:/app/results" vix-rule-after-the-paper

clean:
	rm -rf results
