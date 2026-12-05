FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 DATA_DIR=/data IMAGE_DIR=/images
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m app && mkdir -p /data /images && chown app /data /images
USER app
EXPOSE 5000
CMD ["gunicorn", "-w", "2", "-b", "0.0.0.0:5000", "app:app"]