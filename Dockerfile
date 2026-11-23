FROM python:3.14-slim-trixie AS dashboard

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --user-group --uid 10001 --shell /usr/sbin/nologin testflow \
    && install -d -o testflow -g testflow /app/artifacts
COPY testflow/ testflow/
USER testflow
EXPOSE 8090
ENTRYPOINT ["python", "-m", "testflow"]
CMD ["dashboard"]

FROM dashboard AS runner
USER root
COPY requirements-test.txt .
RUN apt-get update \
    && apt-get install -y --no-install-recommends chromium chromium-driver fonts-liberation \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -r requirements-test.txt
COPY pytest.ini .
COPY tests/ tests/
ENV TESTFLOW_CHROME=/usr/bin/chromium TESTFLOW_CHROMEDRIVER=/usr/bin/chromedriver TESTFLOW_CONTAINER=1
USER testflow
CMD ["run"]
