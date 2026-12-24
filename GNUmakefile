# The pinned M0 recipe includes Makefile. Keep its bytes unchanged.
include Makefile

LOCAL_PROFILE ?= all
LOCAL_SDK_REPORT ?=
LOCAL_SDK_DIR ?=

.PHONY: check-fast test-engine test-loop test-work test-process test-tty test-ci \
	check-planner check-runtime check-host check-guest check-package check-network check-release verification-check
check-fast:
	"$(PYTHON)" scripts/dev.py check-fast --profile "$(LOCAL_PROFILE)" $(if $(LOCAL_SDK_REPORT),--supplier-report "$(LOCAL_SDK_REPORT)",) $(if $(LOCAL_SDK_DIR),--supplier-dir "$(LOCAL_SDK_DIR)",)

test-engine test-loop test-work test-process test-tty test-ci:
	"$(PYTHON)" scripts/dev.py check-fast --profile "$(patsubst test-%,%,$@)" $(if $(LOCAL_SDK_REPORT),--supplier-report "$(LOCAL_SDK_REPORT)",) $(if $(LOCAL_SDK_DIR),--supplier-dir "$(LOCAL_SDK_DIR)",)

# Semantic verification families.  The historical `check` target remains a
# compatibility entry point while new automation selects one of these seams.
check-planner:
	"$(PYTHON)" -m unittest discover -s tests/contracts -p "test_verification_semantics.py"

check-runtime:
	"$(PYTHON)" scripts/dev.py check-fast --profile engine

check-host:
	"$(PYTHON)" scripts/dev.py check-fast --profile process

check-guest:
	"$(PYTHON)" -m unittest discover -s tests/contracts -p "test_*guest*.py"

check-package:
	"$(PYTHON)" -m unittest discover -s tests/contracts -p "test_*package*.py"

check-network:
	"$(PYTHON)" -m unittest discover -s tests/contracts -p "test_*network*.py"

check-release:
	"$(PYTHON)" -m unittest discover -s tests/contracts -p "test_*release*.py"

verification-check: check-planner
