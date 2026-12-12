with events as (

    select * from {{ ref('stg_cmms_events') }}

),

flagged as (

    select
        e.*,
        e.calculated_days_on_wing < 0 as is_negative_interval,
        e.tsn_off is not null
            and e.tsn_on is not null
            and e.tsn_off < e.tsn_on as is_tsn_inverted,
        e.csn_off is not null
            and e.csn_on is not null
            and e.csn_off < e.csn_on as is_csn_inverted,
        e.engine_id is null
            or e.part_id is null
            or e.off_date is null
            or e.on_date is null as is_missing_critical,
        e.tsn_off is null or e.tsn_on is null as is_missing_tsn,
        e.csn_off is null or e.csn_on is null as is_missing_csn
    from events e

),

ranked as (

    select
        *,
        row_number() over (
            partition by event_key
            order by off_date, on_date
        ) as duplicate_rank
    from flagged

)

select
    *,
    duplicate_rank > 1 as is_duplicate_key
from ranked
