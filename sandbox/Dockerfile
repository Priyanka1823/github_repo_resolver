
# FROM python:3.11-slim

# RUN pip install --no-cache-dir pytest

# WORKDIR /workspace

# CMD ["python", "-m", "pytest", "-q"]


FROM python:3.11-slim

WORKDIR /workspace

# Install dependencies from the target repository
COPY requirements.txt /tmp/requirements.txt

RUN pip install --no-cache-dir -r /tmp/requirements.txt

CMD ["python", "-m", "pytest", "-q"]

