with intervals as (

    select * from {{ ref('fct_engine_intervals') }}

)

select *
from intervals
where audit_level = 'pass'
    and off_date is not null
    and on_date is not null
    and (
        is_negative_interval
        or is_tsn_inverted
        or is_csn_inverted
        or is_missing_critical
    )
