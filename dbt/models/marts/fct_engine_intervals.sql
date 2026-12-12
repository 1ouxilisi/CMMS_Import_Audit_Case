{{ config(
    materialized='incremental',
    unique_key='event_uid',
    incremental_strategy='delete+insert'
) }}

with quality as (

    select * from {{ ref('int_event_quality') }}

),

final as (

    select
        md5(concat_ws(
            '|',
            coalesce(event_key, '∅'),
            cast(duplicate_rank as varchar),
            coalesce(engine_id, '∅'),
            coalesce(part_id, '∅'),
            coalesce(cast(off_date as varchar), '∅'),
            coalesce(cast(on_date as varchar), '∅'),
            coalesce(cast(tsn_off as varchar), '∅'),
            coalesce(cast(tsn_on as varchar), '∅'),
            coalesce(cast(csn_off as varchar), '∅'),
            coalesce(cast(csn_on as varchar), '∅')
        )) as event_uid,
        *,
        case
            when not is_missing_critical
                and not is_negative_interval
                and not is_tsn_inverted
                and not is_csn_inverted
                and not is_duplicate_key
            then true
            else false
        end as is_interval_math_ready
    from quality
    {% if is_incremental() %}
    where off_date is null
       or off_date >= (
        select coalesce(max(off_date), date '1900-01-01') - interval 7 day
        from {{ this }}
    )
    {% endif %}

)

select * from final
