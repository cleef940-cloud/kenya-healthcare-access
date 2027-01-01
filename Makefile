PYTHON ?= python3
export PYTHONPATH := $(CURDIR)/src

.PHONY: all data clean analysis maps qgis dashboard report notebooks reproduce

all: reproduce

data:
	$(PYTHON) scripts/00_download_data.py

clean: data
	$(PYTHON) scripts/01_clean_data.py

analysis: clean
	$(PYTHON) scripts/02_accessibility_analysis.py

maps: analysis
	$(PYTHON) scripts/03_make_maps.py

qgis: maps
	QT_QPA_PLATFORM=offscreen $(PYTHON) scripts/04_build_qgis.py

dashboard: qgis
	$(PYTHON) scripts/05_build_dashboard.py

report: dashboard
	$(PYTHON) scripts/06_build_report.py

notebooks: report
	$(PYTHON) scripts/07_execute_notebooks.py

reproduce: notebooks
	@echo "Pipeline complete. Open dashboard/index.html or run: python3 -m http.server 8765 --directory dashboard"
