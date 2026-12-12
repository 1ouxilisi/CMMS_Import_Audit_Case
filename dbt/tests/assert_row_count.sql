with counts as (

    select count(*) as row_count
    from {{ ref('stg_cmms_events') }}

)

select *
from counts
where row_count <> 141
