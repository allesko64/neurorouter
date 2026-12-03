# Docker example (OpenAI-compatible package server)

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY backend/ /app/backend/
RUN pip install -e "/app/backend[server]"
COPY neuroroute.yaml /app/neuroroute.yaml
ENV GROQ_API_KEY= \
    OPENAI_API_KEY= \
    MISTRAL_API_KEY=
EXPOSE 8080
CMD ["neuroroute", "serve", "--config", "/app/neuroroute.yaml", "--host", "0.0.0.0", "--port", "8080"]
```

Build and run:

```bash
docker build -t neuroroute-serve -f docs/package/Dockerfile.example .
docker run --rm -p 8080:8080 \
  -e GROQ_API_KEY -e OPENAI_API_KEY \
  neuroroute-serve
```

The existing repo `Dockerfile` still runs the full demo FastAPI app on port 8000 for the website.
