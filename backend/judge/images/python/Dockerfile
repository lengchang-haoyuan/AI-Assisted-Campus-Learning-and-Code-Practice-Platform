FROM python:3.12.12-slim-bookworm
COPY runner.py /runner.py
USER 65534:65534
WORKDIR /tmp
ENTRYPOINT ["python", "-I", "-B", "/runner.py"]
