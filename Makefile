# Cvelio. Run `make` for commands and options.
.DEFAULT_GOAL := help
.PHONY: help init enrich cv report show templates doctor test clean

RUN := uv run --quiet cvelio

COMMON := $(if $(PROFILE),--profile "$(PROFILE)") $(if $(PROVIDER),--provider $(PROVIDER)) $(if $(MODEL),--model "$(MODEL)")
BUILD  := $(if $(COMPANY),--company "$(COMPANY)") $(if $(ROLE),--role "$(ROLE)") $(if $(FILE_ROLE),--file-role "$(FILE_ROLE)") $(if $(MARKET),--market "$(MARKET)") \
          $(if $(TEMPLATE),--template $(TEMPLATE)) $(if $(FILL),--fill $(FILL)) $(if $(FORCE),--force) $(if $(OVERWRITE),--overwrite) \
          $(if $(LANGUAGE),--lang "$(LANGUAGE)") $(if $(PAGES),--pages $(PAGES)) $(if $(OUT),--out "$(OUT)")
REPORT := $(if $(ID),--id "$(ID)") $(if $(COMPANY),--company "$(COMPANY)") $(if $(ROLE),--role "$(ROLE)") \
          $(if $(FILE),--file "$(FILE)") $(if $(LIMIT),--limit "$(LIMIT)")

BOLD   := \033[1m
DIM    := \033[2m
CYAN   := \033[36m
GREEN  := \033[32m
YELLOW := \033[33m
RESET  := \033[0m

help:
	@printf '\n'
	@printf '  $(BOLD)Cvelio$(RESET) $(DIM)— one career profile, tailored LaTeX PDFs per application$(RESET)\n\n'
	@printf '  $(YELLOW)SETUP$(RESET)\n'
	@printf '    $(CYAN)%-32s$(RESET) %s\n' 'make init' 'Set voice, gender, keys, profile (paste + EOF), and enrich'
	@printf '    $(CYAN)%-32s$(RESET) %s\n' 'make init FROM="cv.pdf notes"' 'Build initial profile from existing documents'
	@printf '    $(CYAN)%-32s$(RESET) %s\n' 'make enrich' 'Refresh GitHub (user + orgs) and LinkedIn evidence'
	@printf '    $(CYAN)%-32s$(RESET) %s\n' 'make doctor' 'Check Tectonic, profile, evidence, and API keys'
	@printf '\n'
	@printf '  $(YELLOW)BUILD RESUMES$(RESET)\n'
	@printf '    $(CYAN)%-46s$(RESET) %s\n' 'pbpaste | make cv' 'Tailor all 3 templates from clipboard (prompts for company)'
	@printf '    $(CYAN)%-46s$(RESET) %s\n' 'make cv' 'Paste job posting interactively and end with EOF'
	@printf '    $(CYAN)%-46s$(RESET) %s\n' 'pbpaste | make cv COMPANY=Stripe' 'Build into ~/Desktop/cvelio/stripe/<template>/<name>-<role>.pdf'
	@printf '    $(CYAN)%-46s$(RESET) %s\n' 'make cv ROLE="Backend Developer"' 'No posting? Synthesize requirements from history + market'
	@printf '    $(CYAN)%-46s$(RESET) %s\n' 'make cv ROLE="QA Lead" MARKET="LATAM hybrid"' 'Target a generic role with region/work-mode context'
	@printf '    $(CYAN)%-46s$(RESET) %s\n' 'make cv ROLE="..." PROVIDER=anthropic' 'Target with Anthropic (uses default claude-opus-5-5)'
	@printf '    $(CYAN)%-46s$(RESET) %s\n' 'make cv ROLE="..." PROVIDER=openrouter' 'Target with OpenRouter (uses default anthropic/claude-opus-5.5)'
	@printf '\n'
	@printf '  $(YELLOW)BUILD OPTIONS$(RESET)\n'
	@printf '    $(GREEN)%-22s$(RESET) %s\n' 'COMPANY=name' 'Target company folder (prompted if omitted)'
	@printf '    $(GREEN)%-22s$(RESET) %s\n' 'ROLE="title"' 'Use this title in the filename; synthesize a brief if stdin is empty'
	@printf '    $(GREEN)%-22s$(RESET) %s\n' 'FILE_ROLE="title"' 'Use this role in the PDF filename (still reads the posting)'
	@printf '    $(GREEN)%-22s$(RESET) %s\n' 'MARKET="region mode"' 'Market context for ROLE= (e.g. "LATAM hybrid", "US Remote")'
	@printf '    $(GREEN)%-22s$(RESET) %s\n' 'TEMPLATE=name' 'corporate | engineering | modern (default: all 3)'
	@printf '    $(GREEN)%-22s$(RESET) %s\n' 'PROVIDER=name' 'anthropic | gemini | openrouter (default: random per template)'
	@printf '    $(DIM)%-22s %s$(RESET)\n' '' 'Automatically uses top model (anthropic: claude-opus-5-5,'
	@printf '    $(DIM)%-22s %s$(RESET)\n' '' 'gemini: gemini-3.8-flash, openrouter: anthropic/claude-opus-5.5)'
	@printf '    $(GREEN)%-22s$(RESET) %s\n' 'MODEL=name' 'Optional: override provider default model (rarely needed)'
	@printf '    $(GREEN)%-22s$(RESET) %s\n' 'LANGUAGE=Spanish' 'Output language (default: English)'
	@printf '    $(GREEN)%-22s$(RESET) %s\n' 'PAGES=1|2' 'Target page count (default: template default)'
	@printf '    $(GREEN)%-22s$(RESET) %s\n' 'OUT=dir' 'Output root folder (default: ~/Desktop/cvelio or $CVELIO_OUT)'
	@printf '    $(GREEN)%-22s$(RESET) %s\n' 'PROFILE=path' 'Alternate profile YAML (default: ~/.config/cvelio/profile.yaml)'
	@printf '    $(GREEN)%-22s$(RESET) %s\n' 'FILL=0..1' 'Target match / gap-filling level (default: 0.8)'
	@printf '    $(DIM)%-22s %s$(RESET)\n' '' '0 = strict (profile facts only)'
	@printf '    $(DIM)%-22s %s$(RESET)\n' '' '0.8 = bridges plausible skill gaps toward ~80% match (compared in Match)'
	@printf '    $(DIM)%-22s %s$(RESET)\n' '' '1 = aspirational draft; watermarked above 0.8 (80% Pareto)'
	@printf '    $(GREEN)%-22s$(RESET) %s\n' 'FORCE=1' 'Omit the DRAFT watermark even when FILL > 0.8 (80%)'
	@printf '    $(GREEN)%-22s$(RESET) %s\n' 'OVERWRITE=1' 'Replace existing PDF in place instead of creating dated version folders'
	@printf '\n'
	@printf '  $(YELLOW)INSPECT & CLEAN$(RESET)\n'
	@printf '    $(CYAN)%-32s$(RESET) %s\n' 'make report' 'List saved CV runs, winners, models, Match, Grounded & Study gap'
	@printf '    $(CYAN)%-32s$(RESET) %s\n' 'make report ID=1' 'Show full comparison table, guide & bridged claims (or COMPANY=/ROLE=/FILE=)'
	@printf '    $(CYAN)%-32s$(RESET) %s\n' 'make show' 'Print paths to profile, evidence & SQLite DB (FULL=1 dumps all)'
	@printf '    $(CYAN)%-32s$(RESET) %s\n' 'make templates' 'List available resume styles'
	@printf '    $(CYAN)%-32s$(RESET) %s\n' 'make test' 'Run unit, integration, and end-to-end tests with HTML coverage'
	@printf '    $(CYAN)%-32s$(RESET) %s\n' 'make clean' 'Delete caches, .venv, web/ & docs-site/ build artifacts (keeps resumes & ~/.config/cvelio)'
	@printf '\n'

init:
	@$(RUN) init $(COMMON) $(if $(FORCE),--force) $(FROM)

enrich:
	@$(RUN) enrich $(COMMON) $(if $(ONLY),--only $(ONLY)) $(if $(LINKEDIN),--linkedin "$(LINKEDIN)")

cv:
	@$(RUN) build $(COMMON) $(BUILD)

report:
	@$(RUN) report $(REPORT)

show:
	@$(RUN) show $(COMMON) $(if $(FULL),--full)

templates:
	@$(RUN) templates

doctor:
	@$(RUN) doctor $(COMMON)

test:
	@uv run --quiet --locked coverage erase
	@status=0; uv run --quiet --locked coverage run -m pytest -q -ra $(TEST_ARGS) || status=$$?; \
		uv run --quiet --locked coverage combine --quiet && \
		uv run --quiet --locked coverage report && \
		uv run --quiet --locked coverage html && \
		uv run --quiet --locked python -c 'from pathlib import Path; print("HTML coverage:", Path("htmlcov/index.html").resolve().as_uri())' || exit $$?; \
		exit $$status

clean:
	@rm -rf dist build .venv .pytest_cache .ruff_cache htmlcov .coverage .coverage.* \
		web/dist web/.astro web/node_modules docs-site/dist docs-site/.astro docs-site/node_modules
	@find . -name __pycache__ -type d -prune -exec rm -rf {} +
	@find . -type f \( -name '*.aux' -o -name '*.log' -o -name '*.out' -o -name '*.fls' -o -name '*.fdb_latexmk' \
	    -o -name '*.synctex.gz' -o -name '*.xdv' -o -name '*.toc' -o -name '*.fit' -o -name '.DS_Store' \) -delete
	@echo "Clean. Your resumes (~/Desktop/cvelio) and settings (~/.config/cvelio) were not touched."
