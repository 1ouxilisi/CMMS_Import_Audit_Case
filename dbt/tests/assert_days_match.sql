with intervals as (

    select *
    from {{ ref('stg_cmms_events') }}
    where audit_days_on_wing is not null

)

select *
from intervals
where calculated_days_on_wing <> audit_days_on_wing
