FROM python:3.12-slim-trixie
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends poppler-utils tesseract-ocr tesseract-ocr-eng ffmpeg libglib2.0-0t64 \
    && rm -rf /var/lib/apt/lists/* && useradd -u 10001 -M app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG MEDIA_NEURAL_IMAGE_ENABLED=0
ARG MEDIA_NEURAL_VOICE_ENABLED=0
ARG MEDIA_NEURAL_FACE_ENABLED=0
ARG MEDIA_NEURAL_VIDEO_ENABLED=0
RUN if [ "$MEDIA_NEURAL_IMAGE_ENABLED" = 1 ] || [ "$MEDIA_NEURAL_VOICE_ENABLED" = 1 ] || [ "$MEDIA_NEURAL_FACE_ENABLED" = 1 ] || [ "$MEDIA_NEURAL_VIDEO_ENABLED" = 1 ]; then pip install --no-cache-dir 'onnxruntime>=1.20,<2'; fi
COPY app.py inspect_media.py authenticity.py train_authenticity.py activate_authenticity.py test_authenticity.py prepare_authenticity.py test_prepare_authenticity.py prepare_real_benchmark.py train_real_authenticity.py test_real_benchmark.py neural_image.py test_neural_image.py neural_voice.py voice_features.py test_neural_voice.py neural_visual.py visual_features.py test_neural_visual.py transfer_features.py test_transfer_features.py ./
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
USER 10001
EXPOSE 8000
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000","--no-access-log","--limit-concurrency","8"]
