PY ?= python3
PYTHONPATH := src

.PHONY: demo test clean

demo:
	PYTHONPATH=$(PYTHONPATH) $(PY) -m flowprint.cli analyze \
		--log examples/invoice-approval/event_log.csv \
		--rubric examples/invoice-approval/rubric.json \
		--out output/invoice-approval

test:
	PYTHONPATH=$(PYTHONPATH) $(PY) -m unittest discover -s tests -v

clean:
	rm -rf output/invoice-approval .pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
