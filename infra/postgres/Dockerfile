FROM postgres@sha256:f9cf3e1f0066f0eb0c48707d864f0ac5941e9ff454a072077d97a4d278d07d73
# Run directly as postgres: the root-to-user switching helper is unnecessary.
RUN rm /usr/local/bin/gosu
USER postgres
