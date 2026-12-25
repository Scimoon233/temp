PYTHON ?= python
.PHONY: all experiment figures tables pdf notes clean
all: experiment
	$(MAKE) figures
	$(MAKE) pdf
	$(MAKE) notes
experiment:
	OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 $(PYTHON) code/jump_multigrid.py
figures:
	$(PYTHON) code/make_figures.py
	$(PYTHON) code/make_slide_figures.py
tables:
	$(PYTHON) code/make_tables.py
pdf: tables
	latexmk -xelatex -interaction=nonstopmode -halt-on-error -outdir=.build presentation.tex
	cp .build/presentation.pdf presentation.pdf
notes:
	pandoc speaker_notes.md --from=markdown+tex_math_single_backslash --pdf-engine=xelatex --toc --toc-depth=2 -V documentclass=article -V mainfont='Noto Serif CJK SC' -V sansfont='Noto Sans CJK SC' -V monofont='Noto Sans Mono CJK SC' -V fontsize=10pt -V geometry:margin=23mm -V colorlinks=true -H notes_header.tex -o speaker_notes.pdf
clean:
	rm -rf .build .plot-cache
