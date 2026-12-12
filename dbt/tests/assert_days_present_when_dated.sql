with intervals as (

    select * from {{ ref('stg_cmms_events') }}

)

select *
from intervals
where off_date is not null
    and on_date is not null
    and calculated_days_on_wing is null
