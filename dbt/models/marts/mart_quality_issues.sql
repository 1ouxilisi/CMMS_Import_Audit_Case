with intervals as (

    select * from {{ ref('fct_engine_intervals') }}

),

counts as (

    select 'negative_interval' as issue, count(*) as events
    from intervals where is_negative_interval

    union all

    select 'tsn_inverted', count(*)
    from intervals where is_tsn_inverted

    union all

    select 'csn_inverted', count(*)
    from intervals where is_csn_inverted

)

select
    issue,
    events,
    round(100.0 * events / (select count(*) from intervals), 1) as pct_of_events
from counts
order by events desc, issue
