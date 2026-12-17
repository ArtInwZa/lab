# The Cube image has Python 3.13 but no pip.
# Stage 1 installs the Python packages. Stage 2 copies them into Cube's Python path.
FROM python:3.13-slim-trixie AS python_deps
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --target /deps -r /tmp/requirements.txt

FROM cubejs/cube:v1.8.37
COPY --from=python_deps /deps /usr/local/lib/python3.13/dist-packages
