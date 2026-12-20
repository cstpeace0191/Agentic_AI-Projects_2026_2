FROM python:3.12-slim

WORKDIR /app

COPY src/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ .

# Cloud Run and Hugging Face Spaces both set $PORT (HF defaults to 7860);
# this default is for local `docker run`.
ENV PORT=7860
EXPOSE 7860

CMD ["sh", "-c", "uvicorn webapp.server:app --host 0.0.0.0 --port ${PORT}"]
