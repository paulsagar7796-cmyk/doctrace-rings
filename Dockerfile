# DocTrace Rings: offline reviewer app with the fictional demo data built in.
#   docker build -t doctrace-rings .
#   docker run --rm -p 8501:8501 doctrace-rings     then open http://localhost:8501
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir -r requirements.txt && pip install --no-cache-dir -e .

COPY bench ./bench
COPY app ./app
COPY tests ./tests
# Build the fictional benchmark and results once, with the fixed seed, so the app runs offline.
RUN python -m bench.generate --seed 7 && python -m bench.evaluate

EXPOSE 8501
CMD ["streamlit", "run", "app/streamlit_app.py", "--server.address=0.0.0.0", "--server.headless=true", "--browser.gatherUsageStats=false"]
