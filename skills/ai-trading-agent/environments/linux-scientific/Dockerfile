FROM python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS scientific-base

FROM scientific-base AS dependencies
WORKDIR /build
COPY environments/linux-scientific/requirements.lock.txt .
RUN python -c "import platform, sys; assert platform.machine() == 'x86_64' and sys.version_info[:3] == (3, 12, 16)"
RUN python -m pip --isolated download --disable-pip-version-check --no-cache-dir \
    --index-url https://pypi.org/simple --only-binary=:all: --require-hashes \
    --dest /wheels -r requirements.lock.txt
RUN python -m venv /opt/scientific && \
    /opt/scientific/bin/python -m pip --isolated install --disable-pip-version-check --no-cache-dir \
    --no-index --find-links=/wheels --only-binary=:all: --require-hashes -r requirements.lock.txt && \
    /opt/scientific/bin/python -m pip check

FROM scientific-base
COPY --from=dependencies /opt/scientific /opt/scientific
WORKDIR /opt/ai-trading-agent
COPY LICENSE ARCH-LICENSE.txt TZDATA-LICENSE.txt EXCHANGE-CALENDARS-LICENSE.txt THIRD-PARTY-NOTICES.md PROVENANCE.md ./
COPY environments/linux-scientific/qualify.py environments/linux-scientific/requirements.lock.txt ./environments/linux-scientific/
COPY scripts/benchmark_portfolio.py scripts/garch_volatility.py scripts/deterministic_rank.py scripts/price_audit.py scripts/volatility_baselines.py ./scripts/
COPY examples/fictional-benchmark-portfolio.json examples/fictional-daily.csv examples/fictional-daily.audit.json ./examples/
USER 65534:65534
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 HOME=/tmp
ENTRYPOINT ["/opt/scientific/bin/python", "-B"]
CMD ["environments/linux-scientific/qualify.py"]
