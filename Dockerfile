FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
      ffmpeg \
      fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

COPY . .
RUN pip install --no-cache-dir -e ".[dev]"

ENV PYTHONUNBUFFERED=1
CMD ["python", "-c", "print('SlopCO container ready')"]
