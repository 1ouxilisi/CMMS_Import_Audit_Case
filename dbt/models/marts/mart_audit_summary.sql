with intervals as (

    select * from {{ ref('fct_engine_intervals') }}

)

select
    audit_level,
    count(*) as events,
    round(100.0 * count(*) / sum(count(*)) over (), 1) as pct_of_events
from intervals
group by 1
