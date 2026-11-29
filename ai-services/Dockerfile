FROM python:3.12-slim
WORKDIR /app
COPY ai-services/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -u 10001 app
COPY ai-services/app.py ai-services/algorithms.py ai-services/sms_model.py ai-services/structures.py ai-services/threat_index.py ai-services/similarity.py ai-services/benchmark_dsa.py .
COPY ml_pipeline/__init__.py ml_pipeline/runtime.py ./ml_pipeline/
COPY data_pipeline/__init__.py data_pipeline/features.py ./data_pipeline/
ENV PYTHONPATH=/app
USER 10001
EXPOSE 8000
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000"]
