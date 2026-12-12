with counts as (

    select count(distinct part_id) as part_count
    from {{ ref('stg_cmms_events') }}

)

select *
from counts
where part_count <> 7
