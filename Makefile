# Makefile - Taryaq Sovereign Clinical AI Agent
# Track: Best Societal AI Agent | Dubai AI Agents Championship 2026-2027

CC ?= cc
CFLAGS ?= -std=c99 -Wall -Wextra -Werror -O2 -Iadapters
LDFLAGS ?= -lm -lcurl -lsqlite3

UNAME_S := $(shell uname -s)
ifeq ($(UNAME_S),Darwin)
    LIB_EXT = dylib
    SHARED_FLAGS = -dynamiclib
else
    LIB_EXT = so
    SHARED_FLAGS = -shared
endif

BUILD_DIR = build
BIN = $(BUILD_DIR)/taryaq_agent
LIB = $(BUILD_DIR)/libtaryaq.$(LIB_EXT)

ADAPTER_SRCS = adapters/taryaq_clinical_adapter.c \
               adapters/taryaq_formulary_generated.c \
               adapters/taryaq_rag_engine.c \
               adapters/grounding_shield.c \
               adapters/nibras_arabic_fademem_adapter.c \
               adapters/qala_mcp_policy_adapter.c

export TARYAQ_AUDIT_KEY ?= test-key-32-bytes-minimum-000000

all: corpus $(BIN) $(LIB)

corpus:
	python3 tools/build_corpus_index.py
	python3 tools/build_clinical_db.py
	python3 tools/codegen_c99_formulary.py

wasm: corpus | $(BUILD_DIR)
	@if command -v emcc >/dev/null 2>&1; then \
		emcc -std=c99 -Wall -Wextra -Werror -O2 -Iadapters adapters/taryaq_formulary_generated.c \
			-s STANDALONE_WASM=1 --no-entry \
			-s EXPORTED_FUNCTIONS='["_taryaq_wasm_evaluate_pair","_taryaq_c99_drug_count","_taryaq_c99_class_count","_taryaq_c99_interaction_count","_taryaq_c99_renal_rule_count"]' \
			-o $(BUILD_DIR)/taryaq_safety.wasm; \
		echo "[SUCCESS] Built $(BUILD_DIR)/taryaq_safety.wasm via emcc"; \
	elif clang --target=wasm32 --print-targets >/dev/null 2>&1 && command -v wasm-ld >/dev/null 2>&1; then \
		clang --target=wasm32 -std=c99 -Wall -Wextra -Werror -O2 -ffreestanding -nostdlib -Iadapters \
			-Wl,--no-entry -Wl,--export-all \
			adapters/taryaq_formulary_generated.c -o $(BUILD_DIR)/taryaq_safety.wasm; \
		echo "[SUCCESS] Built $(BUILD_DIR)/taryaq_safety.wasm via clang --target=wasm32"; \
	else \
		echo "[INFO] No wasm32 linker (emcc / clang+wasm-ld) installed; verifying freestanding ISO C99 compilation instead."; \
		$(CC) -std=c99 -Wall -Wextra -Werror -O2 -ffreestanding -Iadapters -c adapters/taryaq_formulary_generated.c -o $(BUILD_DIR)/taryaq_formulary_generated.o; \
	fi

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(BIN): src/taryaq_agent.c $(ADAPTER_SRCS) | $(BUILD_DIR)
	$(CC) $(CFLAGS) src/taryaq_agent.c $(ADAPTER_SRCS) $(LDFLAGS) -o $(BIN)

$(LIB): $(ADAPTER_SRCS) | $(BUILD_DIR)
	$(CC) $(CFLAGS) -fPIC $(SHARED_FLAGS) $(ADAPTER_SRCS) -lm -lsqlite3 -o $(LIB)

test: corpus $(BIN) $(LIB)
	@echo "=================================================================="
	@echo " VERIFYING PURE FREESTANDING ISO C99 FORMULARY (ZERO SYSCALLS)"
	@echo "=================================================================="
	$(CC) -std=c99 -Wall -Wextra -Werror -O2 -ffreestanding -Iadapters -c adapters/taryaq_formulary_generated.c -o $(BUILD_DIR)/taryaq_formulary_generated.o
	@echo "[PASS] Pure freestanding ISO C99 formulary compiled cleanly."
	@echo "=================================================================="
	@echo " RUNNING TARYAQ STANDALONE C99 ADAPTER ACCEPTANCE TEST"
	@echo "=================================================================="
	$(CC) $(CFLAGS) -DTARYAQ_STANDALONE_TEST adapters/taryaq_clinical_adapter.c adapters/taryaq_formulary_generated.c adapters/taryaq_rag_engine.c -lm -lsqlite3 -o $(BUILD_DIR)/test_taryaq_adapter
	./$(BUILD_DIR)/test_taryaq_adapter
	@echo "[PASS] Taryaq clinical adapter tests passed."
	@echo "=================================================================="
	@echo " RUNNING TARYAQ STANDALONE RUST ENGINE & C99 FFI BATTERY"
	@echo "=================================================================="
	cargo test -- --nocapture
	@echo "[PASS] Taryaq Rust engine & C99 FFI bridge passed."
	@echo "=================================================================="
	@echo " RUNNING TARYAQ NATIVE CLI ACCEPTANCE BATTERY"
	@echo "=================================================================="
	./$(BIN) --test
	@echo "=================================================================="
	@echo " RUNNING TARYAQ PYTHON ACCEPTANCE SUITE"
	@echo "=================================================================="
	python3 tests/test_taryaq_acceptance.py
	@echo "=================================================================="
	@echo " RUNNING TARYAQ CRYPTOGRAPHIC AUDIT TAMPER SUITE"
	@echo "=================================================================="
	python3 tests/test_audit_tamper.py
	@echo "=================================================================="
	@echo " RUNNING TARYAQ LONGITUDINAL PATIENT TIMELINE SUITE"
	@echo "=================================================================="
	python3 tests/test_patient_timeline.py
	@echo "=================================================================="
	@echo " RUNNING TARYAQ CLINICAL RAG & DHA GROUNDING SUITE"
	@echo "=================================================================="
	python3 tests/test_clinical_rag.py
	@echo "=================================================================="
	@echo " RUNNING TARYAQ GOMAA LONGITUDINAL PATIENT MEMORY SUITE"
	@echo "=================================================================="
	python3 tests/test_taryaq_gomaa.py
	@echo "=================================================================="
	@echo " RUNNING TARYAQ HMAC AUDIT CHAIN VERIFICATION"
	@echo "=================================================================="
	$(MAKE) audit-verify AUDIT_FILE=taryaq_audit.jsonl
	@echo "[SUCCESS] All Taryaq Agent verification suites passed deterministically!"

rag-demo: $(BIN)
	@TARYAQ_AUDIT_KEY="$${TARYAQ_AUDIT_KEY:-test-key-32-bytes-minimum-000000}" ./$(BIN) --rag-demo

timeline-demo: $(BIN)
	@TARYAQ_AUDIT_KEY="$${TARYAQ_AUDIT_KEY:-test-key-32-bytes-minimum-000000}" ./$(BIN) --timeline-demo

audit-verify:
	@TARYAQ_AUDIT_KEY="$${TARYAQ_AUDIT_KEY:?set TARYAQ_AUDIT_KEY}" python3 tools/verify_audit.py --ledger $${AUDIT_FILE:-taryaq_audit.jsonl}

test-rust:
	cargo test -- --nocapture

verify: test audit-verify

clean:
	rm -rf $(BUILD_DIR)
	rm -f taryaq_audit.jsonl qala-audit.jsonl taryaq_encounters.jsonl
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true

.PHONY: all corpus wasm test test-rust verify audit-verify rag-demo timeline-demo clean
