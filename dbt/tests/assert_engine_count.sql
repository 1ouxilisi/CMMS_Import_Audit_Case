with counts as (

    select count(distinct engine_id) as engine_count
    from {{ ref('stg_cmms_events') }}

)

select *
from counts
where engine_count <> 60
