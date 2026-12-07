# Mỗi target tái tạo một phần kết quả. `make all` chạy từ cache LLM, không cần gọi model.
PY := uv run python
.PHONY: test data splits audit eda baselines pilot analysis demo demo-uc all

test:
	uv run pytest -q

data:
	$(PY) -m src.data.rieger
	$(PY) -m src.data.ait

splits:
	$(PY) -m src.data.split

audit:
	$(PY) -m src.data.audit_sample

eda:
	$(PY) -m src.eda

baselines:
	$(PY) -m src.baselines.run
	$(PY) -m src.baselines.loso

# cần Ollama đang chạy (tools/ollama, xem README)
pilot:
	$(PY) -m src.llm.pilot --model qwen3:4b

# demo offline từ cache: make demo (Streamlit) | make demo-uc N=2 (CLI)
demo:
	uv run streamlit run src/app/streamlit_app.py

demo-uc:
	$(PY) -m src.app.demo --uc $(N)

analysis:
	$(PY) -m src.analysis

all: data splits eda baselines analysis test
