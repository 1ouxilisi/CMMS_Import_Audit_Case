with intervals as (

    select * from {{ ref('fct_engine_intervals') }}

)

select *
from intervals
where (off_date is null or on_date is null)
    and is_interval_math_ready
