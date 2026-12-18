-- Fails if a cleaned quote is missing from the quote mart, or if it was
-- matched to a benchmark row that is not the same technology and the
-- nearest available year.
with quotes as (
    select
        record_id as quote_id,
        technology,
        cost_year
    from {{ ref('int_costs_real_eur') }}
    where record_type = 'quote'
),

nearest as (
    select
        q.quote_id,
        min(abs(b.cost_year - q.cost_year)) as nearest_distance
    from quotes as q
    inner join
        {{ ref('mart_capex_benchmark') }} as b
        on q.technology = b.technology
    group by q.quote_id
)

select q.quote_id
from quotes as q
left join {{ ref('mart_quote_vs_benchmark') }} as m on q.quote_id = m.quote_id
left join nearest as n on q.quote_id = n.quote_id
where
    m.quote_id is null
    or m.technology <> q.technology
    or m.benchmark_median_eur_per_mw is null
    or n.nearest_distance is null
    or abs(m.benchmark_year - q.cost_year) <> n.nearest_distance
