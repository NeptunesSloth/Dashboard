FROM python:3.14-slim

WORKDIR /app
COPY requirements.txt ./
# what the app runs on, every package pinned: the same file the Windows download is built from
RUN pip install --no-cache-dir -r requirements.txt
COPY nereid ./nereid
# the start command from before the rename (python -m sect_academy), for a compose file that still names it
COPY sect_academy.py ./

# Progress lives in /data (mount a volume there).
# A volume from before the rename holds academy_state.json: it is copied to nereid_state.json on the
# first start (the old file is kept), see nereid/state.py.
ENV NEREID_FILE=/data/nereid_state.json NEREID_HOST=0.0.0.0 NEREID_PORT=8200
VOLUME /data
EXPOSE 8200
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8200/healthz', timeout=4).status==200 else 1)"
CMD ["python", "-m", "nereid"]
