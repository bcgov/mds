### Postgres 13 Database.

This postgres database is built out of a generic Postgres 13 image.

It is used as a common image for the following workloads:

- Fider
- Metabase

The main database used by core-api uses a separate [Postgres image](../postgres/Dockerfile) for local development and the upstream BCGov Crunchy Postgres GIS image for [CrunchyDB deployments](../../docs/openshift/crunchydb.md), both with PostGIS support.
