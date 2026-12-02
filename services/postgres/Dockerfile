FROM postgres:16.15-bookworm

# =================================== # 
# Packages for PostGIS
# =================================== # 

# postgresql-16-postgis-3: spatial database extender for PostgreSQL
# postgresql-16-postgis-3-scripts: sql scripts for postgis extension

# -y non-interactive : yes
# --no-install-recommends : Install only dependencies and not all recommended dependencies

RUN apt-get update && apt-get install -y --no-install-recommends \
    postgresql-16-postgis-3 \
    postgresql-16-postgis-3-scripts \
    && rm -rf /var/lib/apt/lists/*

# Init Scripts

COPY init.sql /docker-entrypoint-initdb.d/init.sql

RUN mkdir -p /pg_log
RUN chown -R postgres:postgres /pg_log

WORKDIR /docker-entrypoint-initdb.d