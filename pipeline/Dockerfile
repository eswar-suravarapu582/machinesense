# One image for the worker and the replay
FROM python:3.14-slim
# One thread: scoring a single clip on 16 used 12 cores and was slower
ENV PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
WORKDIR /app
COPY pipeline/requirements.txt pipeline/
RUN pip install --no-cache-dir -r pipeline/requirements.txt
COPY . .
USER nobody
CMD ["python", "-m", "pipeline.consumer"]
