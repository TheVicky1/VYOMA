# Rehearsal image only. The organizer does not need this Dockerfile.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp \
    TMPDIR=/tmp XDG_CACHE_HOME=/tmp/cache TORCH_HOME=/tmp/torch \
    OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
COPY requirements/ /opt/requirements/
RUN if [ -f /opt/requirements/release-linux.constraints.txt ]; then \
      python -m pip install --no-cache-dir --upgrade -c /opt/requirements/release-linux.constraints.txt pip; \
    else python -m pip install --no-cache-dir --upgrade pip; fi && \
    if [ -f /opt/requirements/release-linux.constraints.txt ]; then \
      python -m pip install --no-cache-dir -c /opt/requirements/release-linux.constraints.txt torch --index-url https://download.pytorch.org/whl/cpu; \
    else python -m pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu; fi && \
    if [ -f /opt/requirements/release-linux.constraints.txt ]; then \
      python -m pip install --no-cache-dir -c /opt/requirements/release-linux.constraints.txt -r /opt/requirements/engine.txt -r /opt/requirements/platform.txt requests; \
    else \
      python -m pip install --no-cache-dir -r /opt/requirements/engine.txt -r /opt/requirements/platform.txt requests; \
    fi && \
    python -m pip check
# Pin unchanged official source, fetched only during image build.
RUN python - <<'PY'
import hashlib,json,urllib.request
from pathlib import Path
commit='689c8798bbff7f318a1e74878a6985abc646080a'
root=Path('/opt/official/monsoon_r1'); root.mkdir(parents=True)
manifest={}
for name in ['__init__.py','contract.py','client.py','scoring.py','schema_validator.py','repo_scan.py']:
    url=f'https://raw.githubusercontent.com/OfficialAbhinavSingh/yug-monsoon-kit/{commit}/monsoon_r1/{name}'
    data=urllib.request.urlopen(url, timeout=60).read()
    (root/name).write_bytes(data);manifest[name]=hashlib.sha256(data).hexdigest()
Path('/opt/official/source_manifest.json').write_text(json.dumps({'commit':commit,'sha256':manifest},indent=2))
PY
COPY scripts/platform/linux/rehearse.py /opt/rehearse.py
ENV PYTHONPATH=/opt/official
WORKDIR /sub
USER 10001:10001
ENTRYPOINT ["python", "/opt/rehearse.py"]
