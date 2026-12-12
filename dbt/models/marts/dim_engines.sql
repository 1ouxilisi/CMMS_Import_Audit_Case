with intervals as (

    select * from {{ ref('fct_engine_intervals') }}

)

select
    engine_id,
    count(*) as events,
    count(distinct part_id) as parts,
    min(off_date) as first_off_date,
    max(off_date) as last_off_date,
    round(avg(calculated_days_on_wing), 1) as avg_days_on_wing,
    sum(case when audit_level = 'pass' then 1 else 0 end) as pass_events,
    sum(case when audit_level = 'warn' then 1 else 0 end) as warn_events,
    sum(case when audit_level = 'fail' then 1 else 0 end) as fail_events
from intervals
group by 1
