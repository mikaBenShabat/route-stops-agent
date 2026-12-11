# \# Route Stops Agent 🗺️

# 

# An AI agent that finds stops along your driving route in Israel.

# 

# > "I'm driving from Rosh HaAyin to Be'er Sheva and need to buy meat on the way."

# > → The agent finds the route, searches for butcher shops along it, and answers follow-up questions (detour time, opening hours, ratings).

# 

# \*\*Status:\*\* 🚧 Work in progress, currently building the data layer.

# 

# \## Architecture (current)

# 

# ```

# OpenStreetMap (.osm.pbf) ──osm2pgsql──┐

# &#x20;                                      ├──► PostgreSQL + PostGIS (Docker)

# Overture Maps (GeoParquet) ──Python ETL┘

# ```

# 

# \## Tech stack

# 

# \- \*\*PostgreSQL + PostGIS\*\*: spatial database, running in Docker

# \- \*\*osm2pgsql\*\*: loads OpenStreetMap data into PostGIS

# \- \*\*Python\*\* (geopandas, SQLAlchemy): ETL for Overture Maps data

# \- \*\*Coming next\*\*: OSRM (routing), an LLM agent with tool calling, an ML classifier for business categories

# 

# \## Findings so far

# 

# Combining two open data sources turned out to be essential:

# 

# | | OpenStreetMap | Overture Maps |

# |---|---|---|

# | Butcher shops within 5 km of Rosh HaAyin | \*\*0\*\* | \*\*10\*\* |

# | Meat-related places in the region | 312 | 784 |

# | Shops tagged with no type (`shop=yes`) | 168 | n/a |

# 

# \- OSM has detailed roads but sparse business coverage in Israel.

# \- Overture has many more businesses, but includes duplicates and low-confidence records (median confidence: 0.59).

# \- A spatial join between the sources showed that OSM sometimes knows a business but without a category (e.g., a place with "meat" in its name and no `shop` tag). This motivates \*\*entity resolution\*\* and an \*\*ML classifier\*\* later in the project.

# 

# \## Setup

# 

# \### 1. Database

# 

# ```bash

# docker run --name routes-db -e POSTGRES\_PASSWORD=postgres -e POSTGRES\_DB=gis -p 5433:5432 -d postgis/postgis:16-3.4

# docker exec routes-db psql -U postgres -d gis -c "CREATE EXTENSION IF NOT EXISTS hstore;"

# ```

# 

# \### 2. OpenStreetMap data

# 

# Download the Israel extract from \[Geofabrik](https://download.geofabrik.de/asia/israel-and-palestine.html), then load it with \[osm2pgsql](https://osm2pgsql.org):

# 

# ```bash

# osm2pgsql -H 127.0.0.1 -P 5433 -U postgres -d gis --create --slim --hstore --latlong -S default.style israel.osm.pbf

# ```

# 

# \### 3. Overture Maps data

# 

# ```bash

# pip install geopandas pyarrow overturemaps sqlalchemy psycopg2-binary geoalchemy2

# overturemaps download --bbox=34.2,29.45,35.9,33.35 -f geoparquet --type=place -o israel\_places.parquet

# python scripts/load\_overture.py

# ```

# 

# (The scripts currently expect `israel\_places.parquet` in the working directory.)

# 

# \## Data attribution

# 

# \- Map data © \[OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the ODbL.

# \- Places data from \[Overture Maps Foundation](https://overturemaps.org), available under CDLA-Permissive-2.0.

