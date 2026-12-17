# semantic_layer

A dbt project on DuckDB with a small star schema. Use it as the base to practice a semantic layer (dbt MetricFlow, Cube or similar). All data in `seeds/` is fake.

## Star schema

```text
                 ┌──────────────────┐
                 │   dim_date       │
                 │ PK date_day      │
                 └────────▲─────────┘
                          │ order_date
┌──────────────────┐   ┌──┴──────────────────┐   ┌──────────────────┐
│  dim_customers   │   │  fct_order_items    │   │  dim_products    │
│ PK customer_id   ◄───┤ PK order_item_id    ├───► PK product_id    │
│ customer_segment │   │ FK customer_id      │   │ category, brand  │
│ city, country    │   │ FK product_id       │   │ unit_cost        │
└──────────────────┘   │ FK order_date       │   └──────────────────┘
                       │ order_id            │
                       │ order_status        │
                       │ sales_channel       │
                       │ quantity            │
                       │ gross/discount/net  │
                       │ cost_amount         │
                       └─────────────────────┘
```

Grain of `fct_order_items`: one row per order line. The fact keeps all order statuses. Put the filters, for example `order_status = 'completed'`, in the semantic layer.

## Lineage

```text
seeds (raw_*)  ──►  staging (stg_*, views)  ──►  marts (dim_*, fct_*, tables)
```

## Run

From this folder:

```bash
../../.venv/bin/dbt build --profiles-dir .
```

The build writes `semantic_layer.duckdb` in this folder. Set `DBT_DUCKDB_PATH` to use a different path.

## Metrics

The Cube model in `../cubes/` implements these metrics.

| Metric | Definition |
| --- | --- |
| `order_count` | `COUNT(DISTINCT order_id)`, all statuses |
| `completed_order_count` | `COUNT(DISTINCT order_id)` where `order_status = 'completed'` |
| `net_revenue` | `SUM(net_amount)` where `order_status = 'completed'` |
| `gross_margin` | `SUM(net_amount - cost_amount)` where `order_status = 'completed'` |
| `average_order_value` | `net_revenue / completed_order_count` |
| `units_sold` | `SUM(quantity)` where `order_status = 'completed'` |
