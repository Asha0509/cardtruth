FROM python:3.12-slim
WORKDIR /app
COPY cardtruth.py app.py ./
COPY static static
COPY data data
COPY results/summary.json results/summary.json
RUN useradd -m ct && mkdir -p results/cache && chown -R ct results
USER ct
ENV HOST=0.0.0.0 PORT=8000
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/healthz')"
# Keys come from the environment at run time: docker run -e GROQ_API_KEY -e NVIDIA_API_KEY -p 8000:8000 cardtruth
CMD ["python", "-u", "app.py"]
