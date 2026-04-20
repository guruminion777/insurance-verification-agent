# Build from repository root: docker build -f backend/Dockerfile .
FROM python:3.12-slim

WORKDIR /workspace
ENV PYTHONPATH=/workspace

COPY backend/requirements.txt /workspace/backend/requirements.txt
RUN pip install --no-cache-dir -r /workspace/backend/requirements.txt

COPY backend /workspace/backend
COPY test_data /workspace/test_data

# So `uvicorn app.main:app` matches project layout (app lives under backend/).
RUN ln -sfn backend/app /workspace/app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
