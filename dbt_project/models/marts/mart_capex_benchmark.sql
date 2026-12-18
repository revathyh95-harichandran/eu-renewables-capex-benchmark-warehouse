-- Market benchmark per technology and year, in real EUR per MW.
-- Median plus a P25-P75 band across all benchmark points (IRENA + NREL ATB).
-- Written to CSV so Power BI can read it without a database driver.
{{ config(materialized='external', location=var('export_dir') ~ '/mart_capex_benchmark.csv', format='csv') }}

select
    technology || '-' || cast(cost_year as varchar) as benchmark_key,
    technology,
    cost_year,
    round(median(eur_per_mw_real), 0) as median_eur_per_mw_real,
    round(quantile_cont(eur_per_mw_real, 0.25), 0) as p25_eur_per_mw_real,
    round(quantile_cont(eur_per_mw_real, 0.75), 0) as p75_eur_per_mw_real,
    round(median(eur_per_mw_nominal), 0) as median_eur_per_mw_nominal,
    count(*) as n_points,
    count(distinct source) as n_sources,
    string_agg(distinct source, ' + ' order by source) as sources,
    {{ var('price_year') }} as price_year
from {{ ref('int_costs_real_eur') }}
where record_type = 'benchmark'
group by technology, cost_year
order by technology, cost_year
