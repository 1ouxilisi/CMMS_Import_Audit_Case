with intervals as (

    select * from {{ ref('stg_cmms_events') }}

)

select *
from intervals
where off_date is not null
    and on_date is not null
    and event_key is null
