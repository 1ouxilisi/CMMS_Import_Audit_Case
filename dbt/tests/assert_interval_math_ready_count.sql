with counts as (

    select count(*) as ready_rows
    from {{ ref('fct_engine_intervals') }}
    where is_interval_math_ready

)

select *
from counts
where ready_rows <> 106
