# cubes

A Cube semantic layer on top of the dbt star schema in `../semantic_layer/`. One model serves the dashboard (REST or GraphQL) and the agent (SQL API or REST).

```text
../semantic_layer/semantic_layer.duckdb   (dbt marts)
              │
              ▼
      Cube (Docker, port 4000)
      cubes: order_items ──► customers, products, dates
      view:  sales  (the one entry point)
        │                          │
REST / GraphQL :4000        SQL API (Postgres) :15432
        ▼                          ▼
    Dashboard                   AI agent
```

## How the dbt manifest is used

The cubes use the `cube_dbt` package. It reads `../semantic_layer/target/manifest.json`, which dbt writes on each `dbt build`.

```text
dbt build ──► target/manifest.json ──► model/globals.py (cube_dbt, dbt_models())
                                          │
Generated layer   model/cubes/dbt_marts.yml.jinja   (loop over every model in marts/)
                  fct_order_items, dim_customers, dim_products, dim_date
                  name, description, sql_table, dimensions, primary key   public: false
                                          │ extends
Business layer    model/cubes/order_items.yml       (by hand)
                  joins + measures
                                          │
Views             model/views/sales.yml             (by hand, the only public member)
```

- Cube renders the Jinja file to YAML in memory each time it compiles the model. It writes no YAML file.
- A new model in `marts/` becomes a hidden cube after `dbt build` and a Cube restart.
- A dimension exists for each column in the dbt model YAML (`_marts_models.yml`). A column that is only in the SQL does not appear.
- `as_dimensions()` marks a column as the primary key when it has a `primary_key` tag, or both `unique` and `not_null` tests. It ignores the dbt `primary_key` constraint.
- `email` is skipped in the loop, so it is never in Cube.
- A measure name must not be the same as a column name. That is why the measures are `gross_amount_total` and `discount_amount_total`.
- `extends` copies `public: false`, so `order_items` is also hidden. Only the `sales` view is public.

Hidden cubes are blocked only when `CUBEJS_DEV_MODE=false`. In dev mode, the API still answers queries on hidden cubes.

## Files

| Path | Content |
| --- | --- |
| `model/globals.py` | Loads the manifest. Gives Jinja the function `dbt_models()` |
| `model/cubes/dbt_marts.yml.jinja` | Generated layer: one hidden cube for each mart model |
| `model/cubes/order_items.yml` | Business layer: extends `fct_order_items`, adds joins and measures |
| `model/views/sales.yml` | View that the dashboard and the agent query |
| `Dockerfile`, `requirements.txt` | Cube v1.8.37 image with `cube_dbt` 0.6.3 |
| `docker-compose.yml` | Mounts the model and `../semantic_layer` (DuckDB file and manifest) |
| `.env.example` | Local development values. Copy it to `.env`. |

## Run

1. Build the dbt marts. This also writes the manifest:

   ```bash
   cd ../semantic_layer && ../../.venv/bin/dbt build --profiles-dir .
   ```

2. Build and start Cube:

   ```bash
   cd ../cubes && cp -n .env.example .env && docker compose up -d --build
   ```

3. Open the Playground at <http://localhost:4000>.

After a dbt change to columns or models, run `dbt build` and then `docker compose restart cube`. Cube reads the manifest when it compiles the model.

## Query examples

REST API. The token is a JWT signed with `CUBEJS_API_SECRET`. In the Playground, the token is made for you.

```json
{
  "measures": ["sales.net_revenue", "sales.average_order_value"],
  "dimensions": ["sales.customers_country"],
  "timeDimensions": [{"dimension": "sales.order_date", "granularity": "month"}]
}
```

SQL API (user `cube`, password `cube`, database `db`):

```sql
SELECT
    products_category,
    MEASURE(net_revenue) AS net_revenue
FROM sales
GROUP BY 1
ORDER BY 2 DESC;
```

## Metric rules

All revenue, margin, unit and average metrics count `completed` orders only. `order_count`, `gross_amount_total` and `discount_amount_total` count all statuses. The definitions are in `../semantic_layer/README.md`.

## Not done yet

- Multi-tenancy with `securityContext`, `contextToAppId` and `driverFactory`.
- Pre-aggregations.
